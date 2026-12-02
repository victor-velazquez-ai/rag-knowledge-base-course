"""Starter · una pregunta gold y su control negativo."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def validate_question_pair(
    answerable: Mapping[str, Any],
    negative: Mapping[str, Any],
    *,
    known_document_ids: Sequence[str],
    known_chunk_ids: Sequence[str] | None = None,
) -> dict[str, Any]:
    raise NotImplementedError("TODO: valida esquema, IDs y control negativo")


def validate_additions(
    path: Path,
    known_document_ids: set[str],
    known_chunk_ids: set[str] | None = None,
) -> list[Any]:
    raise NotImplementedError("TODO: carga q98/q99 y valida sus contratos")
