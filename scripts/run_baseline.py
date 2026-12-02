"""Baseline vectorial exacto sobre PostgreSQL con embeddings congelados."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime

import numpy as np
import psycopg
from psycopg import sql

from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT, PROJECT_ROOT
from rag_course.db import database, server_info
from rag_course.evals.dataset import load_golden
from rag_course.evals.runner import QueryResult, RetrievalHit, evaluate
from rag_course.ingestion.index import (
    TABLE_NAME,
    TENANT_SCHEMAS,
    load_cached_chunks_and_embeddings,
    load_cached_index,
)
from rag_course.manifests import git_state, sha256_file, write_json


def _raw_uri(connection_url: str) -> str:
    return connection_url.replace("postgresql+psycopg://", "postgresql://", 1)


def _vector_literal(vector: np.ndarray) -> str:
    return json.dumps(vector.astype(float).tolist(), separators=(",", ":"))


def main() -> None:
    data = load_cached_chunks_and_embeddings()
    questions = load_golden(DATA_ROOT / "eval/golden.jsonl")
    question_group = data.manifest["groups"]["questions"]
    question_path = PROJECT_ROOT / question_group["path"]
    if sha256_file(question_path) != question_group["sha256"]:
        raise RuntimeError("Hash inválido para questions.npy")
    question_vectors = np.load(question_path, allow_pickle=False)
    results: dict[str, QueryResult] = {}

    with database() as connection_url:
        reconciliation = load_cached_index(connection_url)
        with psycopg.connect(_raw_uri(connection_url)) as connection:
            for question, query_vector in zip(questions, question_vectors, strict=True):
                started = time.perf_counter()
                schema = TENANT_SCHEMAS[question.tenant_id]
                vector = _vector_literal(query_vector)
                query = sql.SQL(
                    """
                    SELECT langchain_id,
                           langchain_metadata ->> 'document_id',
                           langchain_metadata ->> 'tenant_id',
                           1 - (embedding <=> %s::vector) AS similarity
                    FROM {}.{}
                    WHERE langchain_metadata ->> 'tenant_id' = %s
                      AND (langchain_metadata -> 'allowed_roles')::jsonb @> %s::jsonb
                    ORDER BY embedding <=> %s::vector, langchain_id
                    LIMIT 10
                    """
                ).format(sql.Identifier(schema), sql.Identifier(TABLE_NAME))
                rows = connection.execute(
                    query,
                    (
                        vector,
                        question.tenant_id,
                        json.dumps([question.role]),
                        vector,
                    ),
                ).fetchall()
                hits = tuple(
                    RetrievalHit(
                        chunk_id=row[0],
                        document_id=row[1],
                        tenant_id=row[2],
                        score=float(row[3]),
                    )
                    for row in rows
                )
                results[question.query_id] = QueryResult(
                    question.query_id,
                    hits,
                    "answered",
                    (time.perf_counter() - started) * 1000,
                )
        db_info = server_info()

    report = {
        "schema_version": 1,
        "variant": "vector-exact",
        "backend": "postgresql-pgvector-exact",
        "backend_note": (
            "Cosine distance calculated by pgvector without an approximate vector index; "
            "tenant schema and ACL role are filtered in SQL before LIMIT."
        ),
        "model": data.manifest["model"],
        "dimensions": data.manifest["dimensions"],
        "corpus_hash": json.loads((DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8"))[
            "corpus_hash"
        ],
        "eval_hash": sha256_file(DATA_ROOT / "eval/golden.jsonl"),
        "database": db_info,
        "reconciliation": reconciliation,
        "config": {
            "top_k": 10,
            "metric_k": 5,
            "similarity": "pgvector cosine distance, exact scan",
            "acl_before_retrieval": True,
            "tenant_isolation": "physical allowlisted schema",
        },
        "timestamp_utc": datetime.now(UTC).isoformat(),
        **git_state(PROJECT_ROOT),
        **evaluate(questions, results),
    }
    write_json(ARTIFACTS_ROOT / "evals/baseline-vector.json", report)
    print(json.dumps(report["aggregates"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
