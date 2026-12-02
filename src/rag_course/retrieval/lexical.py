"""PostgreSQL FTS con tenant y ACL aplicados dentro de la consulta."""

from __future__ import annotations

import re
from typing import Any, Protocol

from .models import RetrievalCandidate

_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class CursorLike(Protocol):
    def fetchall(self) -> list[tuple[Any, ...]]: ...


class ConnectionLike(Protocol):
    def execute(self, query: str, params: tuple[Any, ...]) -> CursorLike: ...


def lexical_sql(schema: str, table: str) -> str:
    """SQL legible; los únicos identificadores interpolados se allowlistean."""
    if not _IDENTIFIER.fullmatch(schema) or not _IDENTIFIER.fullmatch(table):
        raise ValueError("Schema o tabla inválidos.")
    return f"""
SELECT
  langchain_id,
  content,
  langchain_metadata,
  ts_rank_cd(
    to_tsvector('english', coalesce(content, '')),
    websearch_to_tsquery('english', %s)
  ) AS lexical_score
FROM "{schema}"."{table}"
WHERE langchain_metadata ->> 'tenant_id' = %s
  AND (langchain_metadata -> 'allowed_roles') ? %s
  AND to_tsvector('english', coalesce(content, ''))
      @@ websearch_to_tsquery('english', %s)
ORDER BY lexical_score DESC, langchain_id
LIMIT %s
""".strip()


def lexical_search(
    connection: ConnectionLike,
    query: str,
    *,
    tenant_id: str,
    role: str,
    schema: str,
    table: str,
    k: int = 10,
) -> list[RetrievalCandidate]:
    """El pasaje prohibido no entra al candidate pool."""
    if not query.strip():
        return []
    if not tenant_id or not role:
        raise ValueError("tenant_id y role deben venir de una identidad confiable.")
    if k <= 0:
        raise ValueError("k debe ser positivo.")
    rows = connection.execute(
        lexical_sql(schema, table),
        (query, tenant_id, role, query, k),
    ).fetchall()
    candidates: list[RetrievalCandidate] = []
    for row in rows:
        chunk_id, text, metadata, lexical_score = row
        metadata = dict(metadata)
        candidates.append(
            RetrievalCandidate(
                chunk_id=str(chunk_id),
                document_id=str(metadata["document_id"]),
                tenant_id=str(metadata["tenant_id"]),
                text=str(text),
                embed_text=str(metadata.get("embed_text", text)),
                page_start=int(metadata.get("page_start", metadata.get("page", 0))),
                page_end=int(
                    metadata.get(
                        "page_end",
                        metadata.get("page_start", metadata.get("page", 0)),
                    )
                ),
                allowed_roles=tuple(str(item) for item in metadata.get("allowed_roles", ())),
                lexical_score=float(lexical_score),
                metadata=metadata,
            )
        )
    return candidates
