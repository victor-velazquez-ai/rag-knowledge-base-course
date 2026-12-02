"""Consultas PostgreSQL reales para las demos de retrieval del grupo 2."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from rag_course.ingestion.index import TABLE_NAME
from rag_course.security.identity import Principal, principal_from_trusted_claims
from rag_course.security.tenancy import TENANT_SCHEMAS, schema_for_principal

from ._group2_support import RankedHit, rrf_fuse

_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_CODE = re.compile(r"\b[A-Z]{2,}(?:-[A-Z0-9]+){2,}\b")
_UPPER_PHRASE = re.compile(r"\b[A-Z][A-Z0-9]{2,}(?:\s+[A-Z][A-Z0-9]{2,})+\b")
_TERM = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")


class CursorLike(Protocol):
    def fetchall(self) -> list[tuple[Any, ...]]: ...


class ConnectionLike(Protocol):
    def execute(self, query: str, params: tuple[Any, ...]) -> CursorLike: ...


def raw_psycopg_uri(sqlalchemy_uri: str) -> str:
    return sqlalchemy_uri.replace("postgresql+psycopg://", "postgresql://", 1)


def database_inventory(connection: ConnectionLike) -> dict[str, Any]:
    rows: dict[str, int] = {}
    for schema in TENANT_SCHEMAS.values():
        schema, table = _table_sql(schema)
        count = connection.execute(f'SELECT count(*) FROM "{schema}"."{table}"', ()).fetchall()
        rows[f"{schema}.{table}"] = int(count[0][0])
    return {"tables": rows, "row_count": sum(rows.values())}


def _trusted_principal(row: Mapping[str, Any]) -> tuple[Principal, str]:
    """Construye identidad desde el fixture firmado, nunca desde la pregunta."""
    role = str(row["role"])
    principal = principal_from_trusted_claims(
        {
            "sub": f"frozen-eval:{row['query_id']}",
            "tenant_id": str(row["tenant_id"]),
            "roles": [role],
        }
    )
    return principal, role


def _table_sql(schema: str, table: str = TABLE_NAME) -> tuple[str, str]:
    if not _IDENTIFIER.fullmatch(schema) or not _IDENTIFIER.fullmatch(table):
        raise ValueError("Schema o tabla fuera de la allowlist.")
    return schema, table


def dense_sql(
    schema: str,
    table: str = TABLE_NAME,
    *,
    restrict_document: bool = False,
) -> str:
    """Coseno exacto sobre la tabla de PGVectorStore con prefiltrado SQL."""
    schema, table = _table_sql(schema, table)
    document_predicate = (
        "  AND langchain_metadata ->> 'document_id' = %s\n" if restrict_document else ""
    )
    return f"""
WITH request AS (SELECT %s::vector AS query_embedding)
SELECT
  langchain_id,
  content,
  langchain_metadata,
  1 - (embedding <=> request.query_embedding) AS dense_score
FROM "{schema}"."{table}"
CROSS JOIN request
WHERE langchain_metadata ->> 'tenant_id' = %s
  AND (langchain_metadata -> 'allowed_roles')::jsonb ? %s
{document_predicate.rstrip()}
ORDER BY embedding <=> request.query_embedding, langchain_id
LIMIT %s
""".strip()


def fts_sql(
    schema: str,
    table: str = TABLE_NAME,
    *,
    restrict_document: bool = False,
) -> str:
    """FTS usa la columna ``fts`` generada e indexada por el loader."""
    schema, table = _table_sql(schema, table)
    document_predicate = (
        "  AND langchain_metadata ->> 'document_id' = %s\n" if restrict_document else ""
    )
    return f"""
WITH request AS (SELECT websearch_to_tsquery('english', %s) AS tsquery)
SELECT
  langchain_id,
  content,
  langchain_metadata,
  ts_rank_cd(fts, request.tsquery) AS lexical_score
FROM "{schema}"."{table}"
CROSS JOIN request
WHERE langchain_metadata ->> 'tenant_id' = %s
  AND (langchain_metadata -> 'allowed_roles')::jsonb ? %s
{document_predicate.rstrip()}
  AND fts @@ request.tsquery
ORDER BY lexical_score DESC, langchain_id
LIMIT %s
""".strip()


def _vector_literal(vector: Sequence[float]) -> str:
    if not vector:
        raise ValueError("El vector de consulta no puede estar vacío.")
    return "[" + ",".join(format(float(value), ".9g") for value in vector) + "]"


def fts_query_text(question: str) -> str:
    """Acota códigos/frases; para prosa permite coincidencia por términos."""
    code = _CODE.search(question)
    if code:
        return code.group(0)
    phrase = _UPPER_PHRASE.search(question)
    if phrase:
        return f'"{phrase.group(0)}"'
    terms = _TERM.findall(question)[:16]
    return " OR ".join(terms) if terms else question


def _hits(rows: Sequence[tuple[Any, ...]], *, channel: str) -> list[RankedHit]:
    hits: list[RankedHit] = []
    for rank, (chunk_id, content, metadata_value, score) in enumerate(rows, start=1):
        metadata = dict(metadata_value)
        fields: dict[str, Any] = {
            "chunk_id": str(chunk_id),
            "document_id": str(metadata["document_id"]),
            "tenant_id": str(metadata["tenant_id"]),
            "page_start": int(metadata.get("page_start", metadata.get("page", 0))),
            "page_end": int(
                metadata.get("page_end", metadata.get("page_start", metadata.get("page", 0)))
            ),
            "page_content": str(content),
            "embed_text": str(metadata.get("embed_text", content)),
        }
        if channel == "dense":
            fields.update(dense_score=float(score), dense_rank=rank)
        elif channel == "fts":
            fields.update(lexical_score=float(score), lexical_rank=rank)
        else:  # pragma: no cover - contrato interno
            raise ValueError(f"Canal desconocido: {channel}")
        hits.append(RankedHit(**fields))
    return hits


def dense_pgvector_rank(
    connection: ConnectionLike,
    row: Mapping[str, Any],
    query_vector: Sequence[float],
    *,
    limit: int = 10,
    document_id: str | None = None,
) -> list[RankedHit]:
    """Consulta pgvector exacto; tenant y rol entran al WHERE antes del LIMIT."""
    if limit <= 0:
        raise ValueError("limit debe ser positivo.")
    principal, role = _trusted_principal(row)
    schema = schema_for_principal(principal)
    params: list[Any] = [_vector_literal(query_vector), principal.tenant_id, role]
    if document_id is not None:
        if not document_id.strip():
            raise ValueError("document_id no puede estar vacío.")
        params.append(document_id)
    params.append(limit)
    rows = connection.execute(
        dense_sql(schema, restrict_document=document_id is not None),
        tuple(params),
    ).fetchall()
    return _hits(rows, channel="dense")


def fts_postgres_rank(
    connection: ConnectionLike,
    row: Mapping[str, Any],
    *,
    limit: int = 10,
    query: str | None = None,
    document_id: str | None = None,
) -> list[RankedHit]:
    """Ejecuta websearch_to_tsquery/ts_rank_cd dentro de PostgreSQL."""
    if limit <= 0:
        raise ValueError("limit debe ser positivo.")
    principal, role = _trusted_principal(row)
    schema = schema_for_principal(principal)
    question = str(row["question"] if query is None else query)
    params: list[Any] = [fts_query_text(question), principal.tenant_id, role]
    if document_id is not None:
        if not document_id.strip():
            raise ValueError("document_id no puede estar vacío.")
        params.append(document_id)
    params.append(limit)
    rows = connection.execute(
        fts_sql(schema, restrict_document=document_id is not None),
        tuple(params),
    ).fetchall()
    return _hits(rows, channel="fts")


def hybrid_postgres_rank(
    connection: ConnectionLike,
    row: Mapping[str, Any],
    query_vector: Sequence[float],
    *,
    limit: int = 10,
    rrf_k: int = 60,
    query: str | None = None,
    document_id: str | None = None,
) -> dict[str, list[RankedHit]]:
    dense = dense_pgvector_rank(
        connection,
        row,
        query_vector,
        limit=limit,
        document_id=document_id,
    )
    lexical = fts_postgres_rank(
        connection,
        row,
        limit=limit,
        query=query,
        document_id=document_id,
    )
    return {
        "dense": dense,
        "lexical": lexical,
        "rrf": rrf_fuse([dense, lexical], k=rrf_k, limit=limit),
    }
