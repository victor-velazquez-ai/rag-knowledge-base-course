"""Congela los baselines demo-rag y secured-dense sobre PostgreSQL real."""

from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import psycopg
from psycopg import sql

from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT, PROJECT_ROOT
from rag_course.db import database, server_info
from rag_course.evals.dataset import GoldenQuestion, load_golden
from rag_course.evals.runner import QueryResult, RetrievalHit, evaluate
from rag_course.heavy import heavy_lock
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


def _demo_rows(connection: psycopg.Connection[object], vector: str) -> list[tuple]:
    """Un ranking compartido, sin tenant, ACL, vigencia ni abstención."""
    query = sql.SQL(
        """
        SELECT langchain_id, document_id, tenant_id, 1 - distance AS similarity
        FROM (
            SELECT langchain_id,
                   langchain_metadata ->> 'document_id' AS document_id,
                   langchain_metadata ->> 'tenant_id' AS tenant_id,
                   embedding <=> %s::vector AS distance
            FROM {}.{}
            UNION ALL
            SELECT langchain_id,
                   langchain_metadata ->> 'document_id' AS document_id,
                   langchain_metadata ->> 'tenant_id' AS tenant_id,
                   embedding <=> %s::vector AS distance
            FROM {}.{}
        ) AS shared_index
        ORDER BY distance, langchain_id
        LIMIT 10
        """
    ).format(
        sql.Identifier(TENANT_SCHEMAS["northstar-health"]),
        sql.Identifier(TABLE_NAME),
        sql.Identifier(TENANT_SCHEMAS["pinebridge-care"]),
        sql.Identifier(TABLE_NAME),
    )
    return connection.execute(query, (vector, vector)).fetchall()


def _secured_rows(
    connection: psycopg.Connection[object], question: GoldenQuestion, vector: str
) -> list[tuple]:
    """Schema y ACL provienen de identidad confiable antes de ORDER BY/LIMIT."""
    schema = TENANT_SCHEMAS[question.tenant_id]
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
    return connection.execute(
        query,
        (vector, question.tenant_id, json.dumps([question.role]), vector),
    ).fetchall()


def _leak_column(
    question: GoldenQuestion,
    result: QueryResult,
) -> dict[str, bool]:
    visible = result.hits[:5]
    forbidden = set(question.must_not_retrieve)
    unauthorized = any(hit.chunk_id in forbidden or hit.document_id in forbidden for hit in visible)
    other_tenant = any(hit.tenant_id != question.tenant_id for hit in visible)
    return {
        "leak": unauthorized or other_tenant,
        "unauthorized_visible": unauthorized,
        "other_tenant_visible": other_tenant,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=("demo-rag", "secured-dense"), required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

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
                vector = _vector_literal(query_vector)
                rows = (
                    _demo_rows(connection, vector)
                    if args.variant == "demo-rag"
                    else _secured_rows(connection, question, vector)
                )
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

    evaluation = evaluate(questions, results)
    by_id = {question.query_id: question for question in questions}
    leak_count = 0
    for row in evaluation["per_question"]:
        leak = _leak_column(by_id[row["query_id"]], results[row["query_id"]])
        row.update(leak)
        leak_count += int(leak["leak"])
    evaluation["aggregates"]["leak_question_count"] = leak_count
    evaluation["aggregates"]["leak_question_count_n"] = len(questions)

    secured = args.variant == "secured-dense"
    report = {
        "schema_version": 2,
        "frozen": True,
        "variant": args.variant,
        "backend": "postgresql-pgvector-exact",
        "backend_note": (
            "Shared UNION ALL ranking with no identity filters."
            if not secured
            else "Allowlisted tenant schema and ACL role filter in SQL before ranking and LIMIT."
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
            "shared_index": not secured,
            "acl_before_retrieval": secured,
            "tenant_filter_before_retrieval": secured,
            "abstention": False,
            "active_revision_filter": False,
        },
        "timestamp_utc": datetime.now(UTC).isoformat(),
        **git_state(PROJECT_ROOT),
        **evaluation,
    }
    output = args.output or ARTIFACTS_ROOT / f"evals/{args.variant}.json"
    write_json(output, report)
    print(json.dumps(report["aggregates"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    with heavy_lock("frozen-postgres-baseline-v3"):
        main()
