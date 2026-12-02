"""rag-3-1: dense retrieval exacto, ACL previa y evaluación congelada."""

from __future__ import annotations

import json
import time

import psycopg

from rag_course.cli import demo_parser
from rag_course.config import OPENAI_EMBEDDING_MODEL
from rag_course.db import database, server_info

from ._group2_postgres import database_inventory, dense_pgvector_rank, raw_psycopg_uri
from ._group2_runtime import capture, evaluate_rows, hit_json, print_ranking
from ._group2_support import load_embedding_map, load_golden_rows

LESSON_ID = "rag-3-1"


def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    embeddings = load_embedding_map()
    questions = load_golden_rows()
    answerable = next(row for row in questions if row["expected_status"] == "answered")

    with database() as uri, psycopg.connect(raw_psycopg_uri(uri)) as connection:
        trace = dense_pgvector_rank(
            connection,
            answerable,
            embeddings[str(answerable["query_id"])],
            limit=10,
        )
        report = evaluate_rows(
            questions,
            lambda row: dense_pgvector_rank(
                connection,
                row,
                embeddings[str(row["query_id"])],
                limit=10,
            ),
        )
        db = {**server_info(), **database_inventory(connection)}

    aggregate = report["aggregates"]
    lines = [
        "Dense retrieval exacto · PostgreSQL + pgvector",
        (
            f"query_id={answerable['query_id']} tenant={answerable['tenant_id']} "
            f"role={answerable['role']}"
        ),
        f"pregunta={answerable['question']}",
        f"db={db['server_version']} pgvector={db['pgvector_extversion']} rows={db['row_count']}",
        "backend=PGVectorStore table + pgvector cosine exacto (<=>)",
        "prefiltro=tenant_id + allowed_roles dentro de SQL, antes de ORDER BY/LIMIT",
        *print_ranking("top-10 dense (ACL aplicada antes del ranking)", trace),
        "agregados=" + json.dumps(aggregate, ensure_ascii=False, sort_keys=True),
    ]
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "recall_at_5": aggregate["recall_at_5"],
            "mrr_at_10": aggregate["mrr_at_10"],
            "unauthorized_hit_rate_at_5": aggregate["unauthorized_hit_rate_at_5"],
            "tenant_leak_rate_at_5": aggregate["tenant_leak_rate_at_5"],
            "db_rows": db["row_count"],
        },
        artifacts={
            "rankings.json": {"query": answerable, "hits": [hit_json(hit) for hit in trace]},
            "eval.json": report,
            "database.json": db,
        },
        provider="openai",
        model_id=OPENAI_EMBEDDING_MODEL,
        run_extra={
            "database": db,
            "embedding_cache_only": True,
            "retrieval_backend": "pgvector-exact-pgvectorstore-table",
            "authorization": "sql-prefilter-tenant-and-role",
        },
    )


if __name__ == "__main__":
    main()
