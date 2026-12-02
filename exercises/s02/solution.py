"""Solución de referencia · sección 2."""

from __future__ import annotations

from collections.abc import Mapping
from html import escape
from typing import Any

from rag_course.ingestion.table_chunks import build_table_row_chunks


def _html_from_row(source: Mapping[str, Any]) -> str:
    headers = "".join(f"<th>{escape(str(value))}</th>" for value in source["headers"])
    values = "".join(f"<td>{escape(str(value))}</td>" for value in source["row"])
    return f"<table><tr>{headers}</tr><tr>{values}</tr></table>"


def repair_table_chunk(
    source: str | Mapping[str, Any],
    *,
    page: int | None = None,
    known_cell: str | None = None,
) -> dict[str, Any]:
    if isinstance(source, str):
        html = source
        metadata: Mapping[str, Any] = {}
    else:
        html = _html_from_row(source)
        metadata = source
        known_cell = known_cell or str(source["row"][0])
    resolved_page = page if page is not None else int(metadata.get("page", 0))
    if resolved_page <= 0:
        raise ValueError("La página de la tabla es obligatoria.")
    chunks = build_table_row_chunks(
        html,
        tenant_id=str(metadata.get("tenant_id", "northstar-health")),
        document_id=str(metadata.get("document_id", "NSH-COMP-310")),
        revision=str(metadata.get("revision", "2026.1")),
        title=str(metadata.get("title", "Incident Reporting and Retention")),
        section_path=["Retention matrix"],
        page=resolved_page,
        allowed_roles=list(metadata.get("allowed_roles", ["clinical_ops", "compliance"])),
        knowledge_version="2026-12-01",
    )
    if known_cell is None:
        raise ValueError("La celda conocida es obligatoria.")
    try:
        chunk = next(item for item in chunks if known_cell in item["page_content"])
    except StopIteration:
        raise ValueError(f"La celda {known_cell!r} no aparece en la tabla.") from None
    return {**chunk, "source_html": html, "table_html": html}
