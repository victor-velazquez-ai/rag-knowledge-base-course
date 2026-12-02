"""Ledger OpenAI compartido, bloqueado y con caché por hash de request."""

from __future__ import annotations

import json
import math
import os
import time
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from langchain_core.messages import BaseMessage

from .config import (
    ARTIFACTS_ROOT,
    OPENAI_CHAT_MODEL,
    OPENAI_EMBEDDING_DIMENSIONS,
    OPENAI_EMBEDDING_MODEL,
)
from .manifests import canonical_json_bytes, sha256_bytes, write_json

COURSE_HARD_CAP_USD = 1.50
CHAT_INPUT_USD_PER_MILLION = 0.10
CHAT_OUTPUT_USD_PER_MILLION = 0.50
EMBEDDING_USD_PER_MILLION = 0.02


@dataclass(frozen=True)
class CachedChatResult:
    content: Any
    model_id: str
    request_hash: str
    cache_hit: bool
    input_tokens: int
    output_tokens: int
    cost_usd: float
    response_metadata: dict[str, Any]


@dataclass(frozen=True)
class CachedEmbeddingResult:
    vectors: list[list[float]]
    model_id: str
    dimensions: int
    request_hash: str
    cache_hit: bool
    input_tokens: int
    cost_usd: float


@contextmanager
def file_lock(path: str | Path, *, timeout_seconds: float = 180.0) -> Iterator[None]:
    """Lock exclusivo de un byte, compatible con Windows y POSIX."""
    lock_path = Path(path)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with lock_path.open("a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        while True:
            try:
                handle.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() - started >= timeout_seconds:
                    raise TimeoutError(f"No se pudo adquirir el lock {lock_path}") from None
                time.sleep(0.05)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class OpenAILedger:
    """Reserva el peor caso antes de llamar y registra el uso después."""

    def __init__(self, path: str | Path | None = None, *, hard_cap_usd: float | None = None):
        self.path = Path(path or ARTIFACTS_ROOT / "openai-ledger.json")
        self.lock_path = self.path.with_suffix(".lock")
        configured = float(os.getenv("OPENAI_COURSE_LIMIT_USD", str(COURSE_HARD_CAP_USD)))
        self.hard_cap_usd = min(hard_cap_usd or configured, COURSE_HARD_CAP_USD)

    def _read(self) -> dict[str, Any]:
        if not self.path.exists():
            return {
                "schema_version": 1,
                "hard_cap_usd": self.hard_cap_usd,
                "calls": [],
                "reservations": {},
            }
        return json.loads(self.path.read_text(encoding="utf-8"))

    def reserve(
        self,
        *,
        request_hash: str,
        lesson_id: str,
        kind: str,
        estimated_max_usd: float,
        lesson_cap_usd: float,
    ) -> str:
        with file_lock(self.lock_path):
            ledger = self._read()
            spent = sum(float(call.get("cost_usd", 0.0)) for call in ledger["calls"])
            pending = sum(
                float(item["estimated_max_usd"]) for item in ledger["reservations"].values()
            )
            lesson_spent = sum(
                float(call.get("cost_usd", 0.0))
                for call in ledger["calls"]
                if call.get("lesson_id") == lesson_id
            )
            lesson_pending = sum(
                float(item["estimated_max_usd"])
                for item in ledger["reservations"].values()
                if item.get("lesson_id") == lesson_id
            )
            if spent + pending + estimated_max_usd > self.hard_cap_usd + 1e-12:
                raise RuntimeError("La reserva excede el límite OpenAI agregado de US$1.50.")
            if lesson_spent + lesson_pending + estimated_max_usd > lesson_cap_usd + 1e-12:
                raise RuntimeError(
                    f"La reserva excede el cap de {lesson_id}: US${lesson_cap_usd:.4f}."
                )
            reservation_id = uuid.uuid4().hex
            ledger["reservations"][reservation_id] = {
                "request_hash": request_hash,
                "lesson_id": lesson_id,
                "kind": kind,
                "estimated_max_usd": round(estimated_max_usd, 10),
                "created_unix": time.time(),
            }
            write_json(self.path, ledger)
            return reservation_id

    def finish(self, reservation_id: str, **observed: Any) -> None:
        with file_lock(self.lock_path):
            ledger = self._read()
            reservation = ledger["reservations"].pop(reservation_id)
            ledger["calls"].append(
                {
                    **reservation,
                    **observed,
                    "completed_unix": time.time(),
                    "cache_hit": False,
                }
            )
            write_json(self.path, ledger)

    def fail(self, reservation_id: str, error: str) -> None:
        with file_lock(self.lock_path):
            ledger = self._read()
            reservation = ledger["reservations"].pop(reservation_id, None)
            if reservation:
                ledger["calls"].append(
                    {
                        **reservation,
                        "cost_usd": 0.0,
                        "status": "failed_before_usage",
                        "error_type": error,
                        "completed_unix": time.time(),
                        "cache_hit": False,
                    }
                )
                write_json(self.path, ledger)

    def snapshot(self) -> dict[str, Any]:
        with file_lock(self.lock_path):
            ledger = self._read()
        total = sum(float(call.get("cost_usd", 0.0)) for call in ledger["calls"])
        return {
            **ledger,
            "total_cost_usd": round(total, 10),
            "remaining_usd": round(self.hard_cap_usd - total, 10),
            "call_count": len(ledger["calls"]),
        }


def request_hash(kind: str, model: str, payload: Any) -> str:
    return sha256_bytes(canonical_json_bytes({"kind": kind, "model": model, "payload": payload}))


def estimate_chat_worst_case(messages: Any, max_output_tokens: int) -> tuple[int, float]:
    input_tokens = math.ceil(len(json.dumps(messages, ensure_ascii=False, default=str)) / 4) + 128
    cost = (
        input_tokens * CHAT_INPUT_USD_PER_MILLION + max_output_tokens * CHAT_OUTPUT_USD_PER_MILLION
    ) / 1_000_000
    return input_tokens, cost


def estimate_embeddings_worst_case(texts: Sequence[str]) -> tuple[int, float]:
    input_tokens = sum(math.ceil(len(text) / 3) + 4 for text in texts)
    return input_tokens, input_tokens * EMBEDDING_USD_PER_MILLION / 1_000_000


def _normalise_messages(
    messages: str | Sequence[BaseMessage | dict[str, Any]],
) -> list[dict[str, Any]]:
    if isinstance(messages, str):
        return [{"role": "user", "content": messages}]
    normalised = []
    for message in messages:
        if isinstance(message, BaseMessage):
            normalised.append({"role": message.type, "content": message.content})
        else:
            normalised.append(dict(message))
    return normalised


def budgeted_openai_chat(
    messages: str | Sequence[BaseMessage | dict[str, Any]],
    *,
    lesson_id: str,
    max_output_tokens: int = 256,
    lesson_cap_usd: float = 0.07,
    ledger: OpenAILedger | None = None,
    cache_root: str | Path | None = None,
) -> CachedChatResult:
    """Invoca `gpt-6-luna` una vez; cache hit no consume presupuesto."""
    from .providers import create_chat_model

    normalised = _normalise_messages(messages)
    digest = request_hash(
        "chat",
        OPENAI_CHAT_MODEL,
        {"messages": normalised, "max_output_tokens": max_output_tokens},
    )
    root = Path(cache_root or ARTIFACTS_ROOT / "request-cache") / "chat"
    cache_path = root / f"{digest}.json"
    with file_lock(cache_path.with_suffix(".lock")):
        if cache_path.exists():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            return CachedChatResult(**{**cached, "cache_hit": True})
        budget = ledger or OpenAILedger()
        estimated_tokens, estimated_cost = estimate_chat_worst_case(normalised, max_output_tokens)
        reservation = budget.reserve(
            request_hash=digest,
            lesson_id=lesson_id,
            kind="chat",
            estimated_max_usd=estimated_cost,
            lesson_cap_usd=lesson_cap_usd,
        )
        try:
            message = create_chat_model("openai", max_tokens=max_output_tokens).invoke(normalised)
            usage = message.usage_metadata or {}
            input_tokens = int(usage.get("input_tokens", estimated_tokens) or estimated_tokens)
            output_tokens = int(usage.get("output_tokens", 0) or 0)
            cost = (
                input_tokens * CHAT_INPUT_USD_PER_MILLION
                + output_tokens * CHAT_OUTPUT_USD_PER_MILLION
            ) / 1_000_000
            metadata = dict(message.response_metadata or {})
            model_id = str(metadata.get("model_name") or OPENAI_CHAT_MODEL)
            result = CachedChatResult(
                content=message.content,
                model_id=model_id,
                request_hash=digest,
                cache_hit=False,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=round(cost, 10),
                response_metadata=metadata,
            )
            write_json(cache_path, asdict(result))
            budget.finish(
                reservation,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=result.cost_usd,
                model_id=model_id,
                status="ok",
            )
            return result
        except Exception as exc:
            budget.fail(reservation, type(exc).__name__)
            raise


def budgeted_openai_embeddings(
    texts: Sequence[str],
    *,
    lesson_id: str = "embeddings",
    lesson_cap_usd: float = 0.01,
    ledger: OpenAILedger | None = None,
    cache_root: str | Path | None = None,
) -> CachedEmbeddingResult:
    """Embeddings por request hash, con tokens observados del endpoint."""
    from openai import OpenAI

    payload = {"texts": list(texts), "dimensions": OPENAI_EMBEDDING_DIMENSIONS}
    digest = request_hash("embeddings", OPENAI_EMBEDDING_MODEL, payload)
    root = Path(cache_root or ARTIFACTS_ROOT / "request-cache") / "embeddings"
    cache_path = root / f"{digest}.json"
    with file_lock(cache_path.with_suffix(".lock")):
        if cache_path.exists():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            return CachedEmbeddingResult(**{**cached, "cache_hit": True})
        budget = ledger or OpenAILedger()
        estimated_tokens, estimated_cost = estimate_embeddings_worst_case(texts)
        reservation = budget.reserve(
            request_hash=digest,
            lesson_id=lesson_id,
            kind="embeddings",
            estimated_max_usd=estimated_cost,
            lesson_cap_usd=lesson_cap_usd,
        )
        try:
            response = OpenAI().embeddings.create(
                model=OPENAI_EMBEDDING_MODEL,
                input=list(texts),
                dimensions=OPENAI_EMBEDDING_DIMENSIONS,
            )
            input_tokens = int(response.usage.prompt_tokens)
            cost = input_tokens * EMBEDDING_USD_PER_MILLION / 1_000_000
            vectors = [
                item.embedding for item in sorted(response.data, key=lambda item: item.index)
            ]
            result = CachedEmbeddingResult(
                vectors=vectors,
                model_id=response.model,
                dimensions=OPENAI_EMBEDDING_DIMENSIONS,
                request_hash=digest,
                cache_hit=False,
                input_tokens=input_tokens,
                cost_usd=round(cost, 10),
            )
            write_json(cache_path, asdict(result))
            budget.finish(
                reservation,
                input_tokens=input_tokens,
                output_tokens=0,
                cost_usd=result.cost_usd,
                model_id=response.model,
                status="ok",
            )
            return result
        except Exception as exc:
            budget.fail(reservation, type(exc).__name__)
            raise
