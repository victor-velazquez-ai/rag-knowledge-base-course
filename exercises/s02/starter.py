"""Starter · reparar un chunk de tabla incompleto."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def repair_table_chunk(
    source: str | Mapping[str, Any],
    *,
    page: int | None = None,
    known_cell: str | None = None,
) -> dict[str, Any]:
    raise NotImplementedError("TODO: conserva headers, HTML, página e ID estable")
