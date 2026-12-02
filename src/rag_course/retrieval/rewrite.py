"""Query rewriting acotado que siempre conserva la pregunta original."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class QueryRewrites(BaseModel):
    model_config = ConfigDict(extra="forbid")

    queries: list[str] = Field(min_length=1, max_length=3)
    rationale: str = Field(default="", max_length=500)


def rewrite_messages(question: str) -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": (
                "Generate two or three concise English retrieval queries for an internal policy "
                "knowledge base. Return JSON only. Do not answer the question."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "original_question": question,
                    "output_schema": {
                        "queries": ["retrieval query", "optional alternate vocabulary"],
                        "rationale": "one short sentence",
                    },
                },
                ensure_ascii=False,
            ),
        },
    ]


def _as_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        texts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") in {"text", "output_text"}:
                texts.append(str(block.get("text", "")))
            elif isinstance(block, str):
                texts.append(block)
        return "\n".join(texts)
    return str(content)


def parse_rewrites(content: Any) -> QueryRewrites:
    match = re.search(r"\{.*\}", _as_text(content), flags=re.DOTALL)
    if not match:
        raise ValueError("La respuesta de rewrite no contiene JSON.")
    return QueryRewrites.model_validate_json(match.group(0))


def bounded_queries(original_question: str, generated: Sequence[str]) -> list[str]:
    """Original primero, máximo dos alternativas y comparación case-insensitive."""
    original = original_question.strip()
    if not original:
        raise ValueError("La pregunta original no puede estar vacía.")
    output = [original]
    seen = {original.casefold()}
    for query in generated:
        cleaned = " ".join(query.split())
        if cleaned and cleaned.casefold() not in seen:
            output.append(cleaned)
            seen.add(cleaned.casefold())
        if len(output) == 3:
            break
    return output
