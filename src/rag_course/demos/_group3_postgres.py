"""PostgreSQL real y métricas congeladas para las demos 5–7."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT, PROJECT_ROOT
from rag_course.evals.dataset import GoldenQuestion, load_golden
from rag_course.evals.runner import QueryResult, RetrievalHit, evaluate
from rag_course.ingestion.index import TABLE_NAME
from rag_course.manifests import sha256_file, sha256_text
from rag_course.security.identity import principal_from_trusted_claims
from rag_course.security.tenancy import schema_for_principal

_CODE = re.compile(r"\b[A-Z]{2,}(?:-[A-Z0-9]+){2,}\b")
_TERM = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")


class CursorLike(Protocol):
    def fetchall(self) -> list[tuple[Any, ...]]: ...


class ConnectionLike(Protocol):
    def execute(self, query: str, params: tuple[Any, ...]) -> CursorLike: ...


@dataclass(frozen=True)
class DatabaseHit:
    chunk_id: str
    document_id: str
    tenant_id: str
    page_start: int
    page_end: int
    revision: str
    page_content: str
    allowed_roles: tuple[str, ...]
    score: float
    rank: int
    channel: str
    metadata: dict[str, Any]

    def as_chunk(self) -> dict[str, Any]:
        return {
            "page_content": self.page_content,
            "score": self.score,
            "metadata": {
                **self.metadata,
                "chunk_id": self.chunk_id,
                "document_id": self.document_id,
                "tenant_id": self.tenant_id,
                "page_start": self.page_start,
                "page_end": self.page_end,
                "revision": self.revision,
                "allowed_roles": list(self.allowed_roles),
            },
        }


def raw_psycopg_uri(sqlalchemy_uri: str) -> str:
    return sqlalchemy_uri.replace("postgresql+psycopg://", "postgresql://", 1)


def _identity(row: Mapping[str, Any]) -> tuple[str, str, str]:
    role = str(row["role"])
    principal = principal_from_trusted_claims(
        {
            "sub": f"frozen-eval:{row['query_id']}",
            "tenant_id": str(row["tenant_id"]),
            "roles": [role],
        }
    )
    return schema_for_principal(principal), principal.tenant_id, role


def _vector_literal(vector: Sequence[float]) -> str:
    if not vector:
        raise ValueError("El embedding de consulta no puede estar vacío.")
    return "[" + ",".join(format(float(value), ".9g") for value in vector) + "]"


def authorized_dense_sql(schema: str) -> str:
    if schema not in {"northstar_health", "pinebridge_care"}:
        raise ValueError("Schema fuera de la allowlist de tenants.")
    return f"""
WITH request AS (SELECT %s::vector AS query_embedding)
SELECT
  langchain_id,
  content,
  langchain_metadata,
  1 - (embedding <=> request.query_embedding) AS score
FROM "{schema}"."{TABLE_NAME}"
CROSS JOIN request
WHERE langchain_metadata ->> 'tenant_id' = %s
  AND (langchain_metadata -> 'allowed_roles')::jsonb ? %s
ORDER BY embedding <=> request.query_embedding, langchain_id
LIMIT %s
""".strip()


def authorized_fts_sql(schema: str) -> str:
    if schema not in {"northstar_health", "pinebridge_care"}:
        raise ValueError("Schema fuera de la allowlist de tenants.")
    return f"""
WITH request AS (SELECT websearch_to_tsquery('english', %s) AS tsquery)
SELECT
  langchain_id,
  content,
  langchain_metadata,
  ts_rank_cd(fts, request.tsquery) AS score
FROM "{schema}"."{TABLE_NAME}"
CROSS JOIN request
WHERE langchain_metadata ->> 'tenant_id' = %s
  AND (langchain_metadata -> 'allowed_roles')::jsonb ? %s
  AND fts @@ request.tsquery
ORDER BY score DESC, langchain_id
LIMIT %s
""".strip()


def _hits(rows: Sequence[tuple[Any, ...]], *, channel: str) -> list[DatabaseHit]:
    hits: list[DatabaseHit] = []
    for rank, (chunk_id, content, metadata_value, score) in enumerate(rows, 1):
        metadata = dict(metadata_value)
        page_start = int(metadata.get("page_start", metadata.get("page", 1)))
        hits.append(
            DatabaseHit(
                chunk_id=str(chunk_id),
                document_id=str(metadata["document_id"]),
                tenant_id=str(metadata["tenant_id"]),
                page_start=page_start,
                page_end=int(metadata.get("page_end", page_start)),
                revision=str(metadata.get("revision", "unknown")),
                page_content=str(content),
                allowed_roles=tuple(str(role) for role in metadata.get("allowed_roles", ())),
                score=float(score),
                rank=rank,
                channel=channel,
                metadata=metadata,
            )
        )
    return hits


def dense_authorized(
    connection: ConnectionLike,
    row: Mapping[str, Any],
    query_vector: Sequence[float],
    *,
    limit: int = 10,
) -> list[DatabaseHit]:
    """Prefiltra tenant/ACL dentro del SQL, antes de ordenar y limitar."""
    if limit <= 0:
        raise ValueError("limit debe ser positivo.")
    schema, tenant_id, role = _identity(row)
    rows = connection.execute(
        authorized_dense_sql(schema),
        (_vector_literal(query_vector), tenant_id, role, limit),
    ).fetchall()
    return _hits(rows, channel="pgvector-exact")


def fts_authorized(
    connection: ConnectionLike,
    row: Mapping[str, Any],
    *,
    query: str | None = None,
    limit: int = 10,
    prepare_query: bool = True,
) -> list[DatabaseHit]:
    """FTS real para consultas nuevas, también con prefiltrado SQL."""
    if limit <= 0:
        raise ValueError("limit debe ser positivo.")
    schema, tenant_id, role = _identity(row)
    text = str(query if query is not None else row["question"])
    if prepare_query:
        text = fts_query_text(text)
    rows = connection.execute(
        authorized_fts_sql(schema),
        (text, tenant_id, role, limit),
    ).fetchall()
    return _hits(rows, channel="postgres-fts")


def fts_query_text(question: str) -> str:
    """Conserva un código exacto; para prosa usa una disyunción acotada."""
    code = _CODE.search(question)
    if code:
        return code.group(0)
    terms = _TERM.findall(question)[:16]
    return " OR ".join(terms) if terms else question


def rrf_database_hits(
    rankings: Sequence[Sequence[DatabaseHit]],
    *,
    k: int = 60,
    limit: int = 10,
) -> list[DatabaseHit]:
    """Fusiona rangos reales sin comparar scores de pgvector y FTS."""
    if k <= 0 or limit <= 0:
        raise ValueError("k y limit deben ser positivos.")
    by_id: dict[str, DatabaseHit] = {}
    scores: dict[str, float] = {}
    for ranking in rankings:
        seen: set[str] = set()
        for position, hit in enumerate(ranking, 1):
            if hit.chunk_id in seen:
                continue
            seen.add(hit.chunk_id)
            by_id.setdefault(hit.chunk_id, hit)
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + position)
    ordered = sorted(scores, key=lambda item_id: (-scores[item_id], item_id))[:limit]
    return [
        replace(
            by_id[item_id],
            score=scores[item_id],
            rank=rank,
            channel="rrf(pgvector-exact,postgres-fts)",
        )
        for rank, item_id in enumerate(ordered, 1)
    ]


def load_frozen_questions(
    path: str | Path = DATA_ROOT / "eval" / "golden.jsonl",
) -> list[GoldenQuestion]:
    return load_golden(path)


def frozen_question(
    *,
    query_id: str | None = None,
    category: str | None = None,
    expected_status: str | None = None,
    tenant_id: str | None = None,
    role: str | None = None,
) -> GoldenQuestion:
    """Selecciona por metadatos congelados, nunca por resultados observados."""
    matches = []
    for question in load_frozen_questions():
        if query_id is not None and question.query_id != query_id:
            continue
        if category is not None and question.category != category:
            continue
        if expected_status is not None and question.expected_status != expected_status:
            continue
        if tenant_id is not None and question.tenant_id != tenant_id:
            continue
        if role is not None and question.role != role:
            continue
        matches.append(question)
    if not matches:
        raise LookupError("Ninguna pregunta congelada coincide con el selector.")
    if query_id is not None and len(matches) != 1:
        raise LookupError(f"query_id ambiguo: {query_id}")
    return matches[0]


def load_query_vectors(
    root: str | Path = ARTIFACTS_ROOT / "embeddings",
) -> dict[str, list[float]]:
    base = Path(root)
    manifest_path = base / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    group = manifest["groups"]["questions"]
    array_path = PROJECT_ROOT / str(group["path"])
    if sha256_file(array_path) != group["sha256"]:
        raise AssertionError("questions.npy no coincide con su manifest.")
    matrix = np.load(array_path, allow_pickle=False)
    if matrix.shape[0] != int(group["count"]):
        raise AssertionError("El conteo de embeddings de preguntas no coincide.")
    by_id: dict[str, list[float]] = {}
    questions = {item.query_id: item for item in load_frozen_questions()}
    for entry in group["entries"]:
        query_id = str(entry["id"])
        question = questions.get(query_id)
        if question is None or sha256_text(question.question) != entry["text_sha256"]:
            raise AssertionError(f"Embedding de pregunta desalineado: {query_id}")
        by_id[query_id] = matrix[int(entry["index"])].astype(float).tolist()
    return by_id


def evaluate_postgres_rankings(
    questions: Sequence[GoldenQuestion],
    rankings: Mapping[str, Sequence[DatabaseHit]],
    *,
    statuses: Mapping[str, str] | None = None,
    latencies_ms: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    results = {
        question.query_id: QueryResult(
            query_id=question.query_id,
            hits=tuple(
                RetrievalHit(hit.chunk_id, hit.document_id, hit.tenant_id, hit.score)
                for hit in rankings.get(question.query_id, ())
            ),
            status=(statuses or {}).get(question.query_id, "answered"),
            latency_ms=float((latencies_ms or {}).get(question.query_id, 0.0)),
        )
        for question in questions
    }
    return evaluate(questions, results)


def run_dense_suite(
    connection: ConnectionLike,
    questions: Sequence[GoldenQuestion],
    vectors: Mapping[str, Sequence[float]],
    *,
    limit: int = 10,
    statuses: Mapping[str, str] | None = None,
) -> tuple[dict[str, list[DatabaseHit]], dict[str, Any]]:
    rankings: dict[str, list[DatabaseHit]] = {}
    latencies: dict[str, float] = {}
    for question in questions:
        started = time.perf_counter()
        rankings[question.query_id] = dense_authorized(
            connection,
            question.model_dump(),
            vectors[question.query_id],
            limit=limit,
        )
        latencies[question.query_id] = (time.perf_counter() - started) * 1000
    report = evaluate_postgres_rankings(
        questions,
        rankings,
        statuses=statuses,
        latencies_ms=latencies,
    )
    return rankings, report


def hits_json(hits: Sequence[DatabaseHit]) -> list[dict[str, Any]]:
    return [asdict(hit) for hit in hits]
