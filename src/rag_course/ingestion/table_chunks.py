"""Filas de tabla citables con encabezados y procedencia estable."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any


@dataclass(frozen=True)
class TableCell:
    text: str
    is_header: bool
    colspan: int = 1
    rowspan: int = 1


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[TableCell]] = []
        self._row: list[TableCell] | None = None
        self._cell_tag: str | None = None
        self._cell_attrs: dict[str, str] = {}
        self._cell_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._row = []
        elif tag in {"th", "td"} and self._row is not None:
            self._cell_tag = tag
            self._cell_attrs = {name: value or "" for name, value in attrs}
            self._cell_text = []

    def handle_data(self, data: str) -> None:
        if self._cell_tag is not None:
            self._cell_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"th", "td"} and tag == self._cell_tag and self._row is not None:
            text = " ".join("".join(self._cell_text).split())
            self._row.append(
                TableCell(
                    text=text,
                    is_header=tag == "th",
                    colspan=max(1, int(self._cell_attrs.get("colspan", "1") or "1")),
                    rowspan=max(1, int(self._cell_attrs.get("rowspan", "1") or "1")),
                )
            )
            self._cell_tag = None
            self._cell_attrs = {}
            self._cell_text = []
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None


def parse_table_html(html: str) -> list[list[TableCell]]:
    parser = _TableParser()
    parser.feed(html)
    if len(parser.rows) < 2:
        raise ValueError("La tabla necesita encabezados y al menos una fila de datos.")
    return parser.rows


def _expanded_text(cells: list[TableCell]) -> list[str]:
    values: list[str] = []
    for cell in cells:
        values.extend([cell.text] * cell.colspan)
    return values


def build_table_row_chunks(
    html: str,
    *,
    tenant_id: str,
    document_id: str,
    revision: str,
    title: str,
    section_path: list[str],
    page: int,
    allowed_roles: list[str],
    knowledge_version: str,
) -> list[dict[str, Any]]:
    """Convierte filas HTML en chunks que repiten headers y página."""
    rows = parse_table_html(html)
    header_row = next((row for row in rows if any(cell.is_header for cell in row)), rows[0])
    headers = _expanded_text(header_row)
    if not headers or any(not header for header in headers):
        raise ValueError("La tabla contiene un encabezado vacío.")

    chunks: list[dict[str, Any]] = []
    data_rows = [row for row in rows if row is not header_row]
    for ordinal, row in enumerate(data_rows):
        values = _expanded_text(row)
        if len(values) != len(headers):
            raise ValueError("La fila no conserva la misma cantidad de columnas que los headers.")
        pairs = " | ".join(
            f"{header}: {value}" for header, value in zip(headers, values, strict=True)
        )
        page_content = f"{title}\n{' > '.join(section_path)}\n{pairs}"
        content_sha256 = hashlib.sha256(page_content.encode("utf-8")).hexdigest()
        chunk_id = f"{tenant_id}:{document_id}:{revision}:{content_sha256[:12]}:{ordinal:04d}"
        chunks.append(
            {
                "chunk_id": chunk_id,
                "page_content": page_content,
                "embed_text": page_content,
                "metadata": {
                    "tenant_id": tenant_id,
                    "document_id": document_id,
                    "revision": revision,
                    "title": title,
                    "section_path": section_path,
                    "page_start": page,
                    "page_end": page,
                    "kind": "table_row",
                    "allowed_roles": allowed_roles,
                    "fictional": True,
                    "content_sha256": content_sha256,
                    "knowledge_version": knowledge_version,
                },
            }
        )
    return chunks
