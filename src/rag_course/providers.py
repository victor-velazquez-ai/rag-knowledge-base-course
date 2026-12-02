"""Fábricas explícitas para Claude y OpenAI; no hay proveedor generativo local."""

from __future__ import annotations

import os
from typing import Literal

from langchain_anthropic import ChatAnthropic
from langchain_claude_agent_sdk import ChatClaudeAgent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from .config import (
    ANTHROPIC_MODEL,
    CLAUDE_SUB_ALIAS,
    OPENAI_CHAT_MODEL,
    OPENAI_EMBEDDING_DIMENSIONS,
    OPENAI_EMBEDDING_MODEL,
)

Provider = Literal["openai", "claude-sub", "anthropic"]


def choose_provider(requested: str | None = None) -> Provider:
    selected = requested or os.getenv("RAG_PROVIDER")
    if not selected:
        selected = "anthropic" if os.getenv("ANTHROPIC_API_KEY") else "claude-sub"
    if selected not in {"openai", "claude-sub", "anthropic"}:
        raise ValueError(f"Proveedor no soportado: {selected}")
    if selected == "openai" and not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY no está definida.")
    if selected == "anthropic" and not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY no está definida.")
    return selected  # type: ignore[return-value]


def create_chat_model(provider: str | None = None, *, max_tokens: int = 256) -> BaseChatModel:
    """Crea chat con una firma común; las llamadas OpenAI usan ``rag_course.budget``."""
    selected = choose_provider(provider)
    if selected == "openai":
        return ChatOpenAI(
            model=OPENAI_CHAT_MODEL,
            use_responses_api=True,
            output_version="responses/v1",
            max_completion_tokens=max_tokens,
            reasoning_effort="none",
        )
    if selected == "anthropic":
        return ChatAnthropic(model=ANTHROPIC_MODEL, max_tokens=max_tokens)
    return ChatClaudeAgent(
        model_name=CLAUDE_SUB_ALIAS,
        max_turns=1,
        extra_options={
            "tools": [],
            "mcp_servers": {},
            "strict_mcp_config": True,
            "setting_sources": [],
        },
        validate_cli_on_init=False,
    )


def create_embeddings_model() -> OpenAIEmbeddings:
    """Construye el adaptador; para invocar y cachear usa ``budgeted_embeddings``."""
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY no está definida.")
    return OpenAIEmbeddings(
        model=OPENAI_EMBEDDING_MODEL,
        dimensions=OPENAI_EMBEDDING_DIMENSIONS,
    )


def provider_identity(provider: str) -> dict[str, object]:
    if provider == "openai":
        return {"provider": provider, "model": OPENAI_CHAT_MODEL}
    if provider == "anthropic":
        return {"provider": provider, "model": ANTHROPIC_MODEL}
    if provider == "claude-sub":
        return {
            "provider": provider,
            "model": CLAUDE_SUB_ALIAS,
            "transport": "Claude Code CLI subscription",
            "metrics_narratable_as_api": False,
        }
    if provider in {"none", "sin-modelo"}:
        return {"provider": "none", "model": None}
    raise ValueError(f"Proveedor no soportado: {provider}")
