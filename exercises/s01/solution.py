"""Solución de referencia · sección 1."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from rag_course.evals.dataset import GoldenQuestion, load_golden


def validate_question_pair(
    answerable: Mapping[str, Any],
    negative: Mapping[str, Any],
    *,
    known_document_ids: Sequence[str],
    known_chunk_ids: Sequence[str] | None = None,
) -> dict[str, Any]:
    positive = GoldenQuestion.model_validate(answerable)
    control = GoldenQuestion.model_validate(negative)
    if positive.query_id == control.query_id:
        raise ValueError("Cada pregunta necesita un query_id distinto.")
    if (
        positive.expected_status != "answered"
        or not positive.gold_document_ids
        or not positive.gold_chunk_ids
    ):
        raise ValueError("La pregunta contestable necesita gold de chunk/documento y answered.")
    known = set(known_document_ids)
    unknown = (set(positive.gold_document_ids) | set(control.gold_document_ids)) - known
    if unknown:
        raise ValueError(f"Documentos gold desconocidos: {sorted(unknown)}")
    if known_chunk_ids is not None:
        unknown_chunks = set(positive.gold_chunk_ids) - set(known_chunk_ids)
        if unknown_chunks:
            raise ValueError(f"Chunks gold desconocidos: {sorted(unknown_chunks)}")
    if control.expected_status == "answered" or not control.must_not_retrieve:
        raise ValueError("El control negativo necesita abstención y must_not_retrieve.")
    return {
        "query_ids": [positive.query_id, control.query_id],
        "known_gold": True,
        "negative_is_guarded": True,
    }


def validate_additions(
    path: Path,
    known_document_ids: set[str],
    known_chunk_ids: set[str] | None = None,
) -> list[GoldenQuestion]:
    questions = load_golden(path)
    if len(questions) != 2:
        raise ValueError("El ejercicio necesita exactamente una pregunta y su control.")
    validate_question_pair(
        questions[0].model_dump(),
        questions[1].model_dump(),
        known_document_ids=known_document_ids,
        known_chunk_ids=known_chunk_ids,
    )
    return questions
