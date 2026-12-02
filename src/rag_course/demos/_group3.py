"""Utilidades pequeñas para las demos empresariales."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage

from rag_course.config import ARTIFACTS_ROOT


def load_chunks(path: Path | None = None) -> list[dict[str, Any]]:
    source = path or ARTIFACTS_ROOT / "chunks.jsonl"
    if not source.exists():
        raise FileNotFoundError(
            "Falta artifacts/chunks.jsonl; espera .coord/data-ready antes de ejecutar esta demo."
        )
    return [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line]


def metadata(chunk: dict[str, Any]) -> dict[str, Any]:
    value = chunk.get("metadata", chunk)
    return dict(value)


def document_id(chunk: dict[str, Any]) -> str:
    return str(metadata(chunk).get("document_id", ""))


def page_content(chunk: dict[str, Any]) -> str:
    meta = metadata(chunk)
    return str(chunk.get("page_content") or chunk.get("text") or meta.get("text") or "")


def short_chunk(chunk: dict[str, Any]) -> dict[str, Any]:
    meta = metadata(chunk)
    return {
        "chunk_id": meta.get("chunk_id"),
        "document_id": meta.get("document_id"),
        "tenant_id": meta.get("tenant_id"),
        "revision": meta.get("revision"),
        "page_start": meta.get("page_start"),
        "allowed_roles": meta.get("allowed_roles", []),
    }


def ansi(stdout: str) -> str:
    lines = stdout.splitlines(keepends=True)
    return "".join(f"\x1b[36m{line.rstrip()}\x1b[0m\n" for line in lines)


def _message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") in {"text", "output_text"}:
                parts.append(str(item.get("text", "")))
        return "\n".join(part for part in parts if part)
    return str(content)


def invoke_generator(
    prompt: str,
    *,
    provider: str | None,
    lesson_id: str,
    offline: bool,
    offline_response: str,
    lesson_cap_usd: float = 0.07,
) -> tuple[str, str, str, dict[str, Any]]:
    if offline:
        return offline_response, "none", "deterministic-fake", {"offline": True, "cache_hit": True}
    from rag_course.providers import choose_provider, create_chat_model, provider_identity

    selected = choose_provider(provider)
    if selected == "openai":
        from rag_course.budget import budgeted_openai_chat

        result = budgeted_openai_chat(
            prompt,
            lesson_id=lesson_id,
            max_output_tokens=220,
            lesson_cap_usd=lesson_cap_usd,
        )
        return (
            _message_text(result.content),
            selected,
            result.model_id,
            {
                "cache_hit": result.cache_hit,
                "request_hash": result.request_hash,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "cost_usd": result.cost_usd,
            },
        )
    message = create_chat_model(selected, max_tokens=220).invoke(prompt)
    identity = provider_identity(selected)
    return (
        _message_text(message.content),
        selected,
        str(message.response_metadata.get("model_name") or identity["model"]),
        {"metrics_narratable_as_api": selected != "claude-sub"},
    )


class RecordedGroundedModel:
    """Adaptador invocable que conserva evidencia de la llamada sin exponer secretos."""

    def __init__(
        self,
        *,
        provider: str | None,
        lesson_id: str,
        offline: bool,
        offline_payload: dict[str, Any],
        lesson_cap_usd: float = 0.07,
    ):
        self.requested_provider = provider
        self.lesson_id = lesson_id
        self.offline = offline
        self.offline_payload = offline_payload
        self.lesson_cap_usd = lesson_cap_usd
        self.provider = "none"
        self.model_id = "deterministic-fake"
        self.call: dict[str, Any] = {"offline": True, "cache_hit": True}

    def invoke(self, messages: Any, **_: Any) -> AIMessage:
        if self.offline:
            return AIMessage(
                content=json.dumps(self.offline_payload, ensure_ascii=False),
                response_metadata={"model_name": self.model_id, "offline": True},
            )
        from rag_course.providers import choose_provider, create_chat_model, provider_identity

        selected = choose_provider(self.requested_provider)
        self.provider = selected
        if selected == "openai":
            from rag_course.budget import budgeted_openai_chat

            result = budgeted_openai_chat(
                messages,
                lesson_id=self.lesson_id,
                max_output_tokens=220,
                lesson_cap_usd=self.lesson_cap_usd,
            )
            self.model_id = result.model_id
            self.call = {
                "cache_hit": result.cache_hit,
                "request_hash": result.request_hash,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "cost_usd": result.cost_usd,
            }
            return AIMessage(
                content=result.content, response_metadata={"model_name": result.model_id}
            )
        message = create_chat_model(selected, max_tokens=220).invoke(messages)
        identity = provider_identity(selected)
        self.model_id = str(message.response_metadata.get("model_name") or identity["model"])
        self.call = {"metrics_narratable_as_api": selected != "claude-sub"}
        return message
