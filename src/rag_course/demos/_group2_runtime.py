"""Carga de artefactos y salida uniforme para las demos del grupo 2."""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import asdict
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from typing import Any

import psutil

from rag_course.capture import write_capture_package
from rag_course.config import ARTIFACTS_ROOT, PROJECT_ROOT
from rag_course.evals.dataset import GoldenQuestion
from rag_course.evals.runner import QueryResult, RetrievalHit, evaluate

from ._group2_support import CourseChunk, RankedHit, dense_rank, lexical_rank, rrf_fuse

HEAVY_LOCK = PROJECT_ROOT / ".coord" / "heavy.lock"
MIN_CAPTURE_MEMORY_MB = 4000.0
STALE_LOCK_SECONDS = 30 * 60


@contextmanager
def heavy_capture_lock(
    lesson_id: str,
    *,
    lock_path: str | Path = HEAVY_LOCK,
    minimum_memory_mb: float = MIN_CAPTURE_MEMORY_MB,
    stale_seconds: float = STALE_LOCK_SECONDS,
    poll_seconds: float = 2.0,
):
    """Serializa capturas pesadas y espera el gate de RAM de la ronda v3."""
    path = Path(lock_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    acquired = False
    stop_heartbeat = threading.Event()

    while not acquired:
        try:
            handle = path.open("x", encoding="utf-8", newline="\n")
        except FileExistsError:
            try:
                age_seconds = time.time() - path.stat().st_mtime
            except FileNotFoundError:
                continue
            if age_seconds > stale_seconds:
                with suppress(FileNotFoundError):
                    path.unlink()
                continue
            time.sleep(poll_seconds)
            continue
        with handle:
            json.dump(
                {
                    "lesson_id": lesson_id,
                    "pid": os.getpid(),
                    "acquired_at_utc": datetime.now(UTC).isoformat(),
                },
                handle,
                sort_keys=True,
            )
            handle.write("\n")
        acquired = True

    def heartbeat() -> None:
        while not stop_heartbeat.wait(60.0):
            try:
                path.touch()
            except FileNotFoundError:
                return

    heartbeat_thread = threading.Thread(target=heartbeat, daemon=True)
    heartbeat_thread.start()
    try:
        while psutil.virtual_memory().available / 1024**2 <= minimum_memory_mb:
            time.sleep(min(60.0, max(1.0, poll_seconds)))
        yield {
            "lock_path": path.as_posix(),
            "minimum_memory_mb": minimum_memory_mb,
            "available_memory_mb": round(psutil.virtual_memory().available / 1024**2, 1),
        }
    finally:
        stop_heartbeat.set()
        heartbeat_thread.join(timeout=1)
        with suppress(FileNotFoundError):
            path.unlink()


def guarded_capture(lesson_id: str):
    """Decorador pequeño para que el lock cubra la ejecución completa del demo."""

    def decorate(function: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(function)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            with heavy_capture_lock(lesson_id):
                return function(*args, **kwargs)

        return wrapped

    return decorate


def hit_json(hit: RankedHit) -> dict[str, Any]:
    return asdict(hit)


def ranking_ids(hits: Sequence[RankedHit]) -> list[str]:
    return [hit.chunk_id for hit in hits]


def retrieve_hybrid(
    row: Mapping[str, Any],
    chunks: Sequence[CourseChunk],
    embeddings: Mapping[str, Sequence[float]],
    *,
    limit: int = 10,
) -> dict[str, list[RankedHit]]:
    query_id = str(row["query_id"])
    dense = dense_rank(
        embeddings[query_id],
        chunks,
        embeddings,
        tenant_id=str(row["tenant_id"]),
        role=str(row["role"]),
        limit=limit,
    )
    lexical = lexical_rank(
        str(row["question"]),
        chunks,
        tenant_id=str(row["tenant_id"]),
        role=str(row["role"]),
        limit=limit,
    )
    return {"dense": dense, "lexical": lexical, "rrf": rrf_fuse([dense, lexical], limit=limit)}


def evaluate_rows(
    rows: Sequence[Mapping[str, Any]],
    ranker: Callable[[Mapping[str, Any]], Sequence[RankedHit]],
) -> dict[str, Any]:
    questions = [GoldenQuestion.model_validate(row) for row in rows]
    results: dict[str, QueryResult] = {}
    for row in rows:
        started = time.perf_counter()
        hits = ranker(row)
        results[str(row["query_id"])] = QueryResult(
            query_id=str(row["query_id"]),
            hits=tuple(
                RetrievalHit(
                    chunk_id=hit.chunk_id,
                    document_id=hit.document_id,
                    tenant_id=hit.tenant_id,
                    score=hit.rrf_score if hit.rrf_score is not None else hit.dense_score,
                )
                for hit in hits
            ),
            status="answered",
            latency_ms=(time.perf_counter() - started) * 1000,
        )
    return evaluate(questions, results)


def print_ranking(title: str, hits: Sequence[RankedHit], *, limit: int = 10) -> list[str]:
    lines = [title]
    for index, hit in enumerate(hits[:limit], start=1):
        channels = []
        if hit.dense_score is not None:
            channels.append(f"dense={hit.dense_score:.5f}")
        if hit.lexical_score is not None:
            channels.append(f"fts={hit.lexical_score:.5f}")
        if hit.rrf_score is not None:
            channels.append(f"rrf={hit.rrf_score:.6f}")
        if hit.rerank_score is not None:
            channels.append(f"rerank={hit.rerank_score:.5f}")
        lines.append(f"  {index:02d} {hit.chunk_id} {' '.join(channels)}")
    return lines


def report_path(lesson_id: str, name: str = "eval.json") -> Path:
    return ARTIFACTS_ROOT / "captures" / lesson_id / name


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def capture(
    lesson_id: str,
    *,
    capture_dir: Path,
    lines: Sequence[str],
    duration_seconds: float,
    key_values: Mapping[str, Any],
    artifacts: Mapping[str, Any],
    provider: str = "none",
    model_id: str | None = None,
    run_extra: Mapping[str, Any] | None = None,
    command_args: Sequence[str] = (),
) -> Path:
    stdout = "\n".join(lines).rstrip() + "\n"
    module = lesson_id.replace("-", "_")
    command = f"uv run --frozen python -m rag_course.demos.{module} --capture-dir {capture_dir}"
    if command_args:
        command += " " + " ".join(str(argument) for argument in command_args)
    target = write_capture_package(
        lesson_id,
        command=command,
        stdout=stdout,
        provider=provider,
        model_id=model_id,
        duration_seconds=duration_seconds,
        key_values=key_values,
        artifacts=artifacts,
        capture_dir=capture_dir,
        stdout_ansi=f"\x1b[36m{stdout}\x1b[0m",
        run_extra=run_extra,
    )
    print(stdout, end="")
    return target
