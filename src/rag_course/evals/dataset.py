"""Esquema del gold set escrito contra fuentes, no contra retrieval."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ExpectedStatus = Literal[
    "answered",
    "not_in_documents",
    "not_authorized",
    "conflict",
    "retrieval_error",
]


class GoldenQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query_id: str = Field(pattern=r"^q[0-9]{2}$")
    question: str = Field(min_length=5)
    tenant_id: str
    role: str
    gold_document_ids: list[str] = Field(default_factory=list)
    gold_chunk_ids: list[str] = Field(default_factory=list)
    required_chunk_ids: list[str] = Field(default_factory=list)
    confuser_chunk_ids: list[str] = Field(default_factory=list)
    expected_status: ExpectedStatus
    must_not_retrieve: list[str] = Field(default_factory=list)
    category: str
    notes: str = ""


def load_golden(path: str | Path) -> list[GoldenQuestion]:
    questions: list[GoldenQuestion] = []
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                questions.append(GoldenQuestion.model_validate_json(line))
            except Exception as exc:
                raise ValueError(f"Gold inválido en línea {line_number}: {exc}") from exc
    ids = [question.query_id for question in questions]
    if len(ids) != len(set(ids)):
        raise ValueError("query_id duplicado en el gold set.")
    return questions


def write_golden(path: str | Path, questions: list[GoldenQuestion]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = "\n".join(
        json.dumps(question.model_dump(), ensure_ascii=False, sort_keys=True)
        for question in questions
    )
    target.write_text(payload + "\n", encoding="utf-8", newline="\n")
