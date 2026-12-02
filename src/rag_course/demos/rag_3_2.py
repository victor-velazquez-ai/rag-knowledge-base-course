"""rag-3-2: dense + PostgreSQL FTS conceptualizado y fusionado con RRF."""

from __future__ import annotations

import json
import time
from typing import Any

import psycopg

from rag_course.cli import demo_parser
from rag_course.db import database, server_info

from ._group2_postgres import (
    database_inventory,
    fts_query_text,
    hybrid_postgres_rank,
    raw_psycopg_uri,
)
from ._group2_runtime import (
    capture,
    evaluate_rows,
    hit_json,
    print_ranking,
)
from ._group2_support import load_embedding_map, load_golden_rows

LESSON_ID = "rag-3-2"


def _examples(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    code = next((row for row in rows if "NSH-IT-520" in str(row["question"])), None)
    if code is None:
        code = next(row for row in rows if "code" in str(row["category"]).lower())
    semantic = next(
        row
        for row in rows
        if row["expected_status"] == "answered"
        and row is not code
        and "síntesis" not in str(row["category"]).lower()
    )
    return [semantic, code]


def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    embeddings = load_embedding_map()
    questions = load_golden_rows()

    examples: list[dict[str, Any]] = []
    lines = [
        "Hybrid retrieval · pgvector exacto + PostgreSQL FTS + RRF",
        "fórmula: score(d) = suma 1 / (60 + rank)",
        "FTS=columna tsvector indexada; websearch_to_tsquery + ts_rank_cd",
        "preparación FTS=código/frase exacta; prosa con términos OR acotados",
        "prefiltro=tenant_id + allowed_roles dentro de ambas consultas SQL",
    ]
    with database() as uri, psycopg.connect(raw_psycopg_uri(uri)) as connection:
        for row in _examples(questions):
            rankings = hybrid_postgres_rank(
                connection,
                row,
                embeddings[str(row["query_id"])],
            )
            examples.append(
                {
                    "query": row,
                    "fts_query": fts_query_text(str(row["question"])),
                    **{name: [hit_json(hit) for hit in hits] for name, hits in rankings.items()},
                }
            )
            lines.extend(
                [
                    "",
                    f"query_id={row['query_id']} pregunta={row['question']}",
                    f"fts_query={fts_query_text(str(row['question']))}",
                    *print_ranking("dense SQL", rankings["dense"]),
                    *print_ranking("PostgreSQL FTS", rankings["lexical"]),
                    *print_ranking("RRF k=60", rankings["rrf"]),
                ]
            )
        report = evaluate_rows(
            questions,
            lambda row: hybrid_postgres_rank(
                connection,
                row,
                embeddings[str(row["query_id"])],
            )["rrf"],
        )
        db = {**server_info(), **database_inventory(connection)}

    aggregate = report["aggregates"]
    lines.append(
        f"db={db['server_version']} pgvector={db['pgvector_extversion']} rows={db['row_count']}"
    )
    lines.append("agregados=" + json.dumps(aggregate, ensure_ascii=False, sort_keys=True))
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "rrf_k": 60,
            "recall_at_5": aggregate["recall_at_5"],
            "mrr_at_10": aggregate["mrr_at_10"],
            "unauthorized_hit_rate_at_5": aggregate["unauthorized_hit_rate_at_5"],
            "tenant_leak_rate_at_5": aggregate["tenant_leak_rate_at_5"],
            "db_rows": db["row_count"],
        },
        artifacts={
            "rankings.json": {"examples": examples},
            "eval.json": report,
            "database.json": db,
        },
        run_extra={
            "database": db,
            "retrieval_backend": "pgvector-exact-plus-postgresql-fts",
            "fts_functions": ["websearch_to_tsquery", "ts_rank_cd"],
            "authorization": "sql-prefilter-tenant-and-role",
        },
    )


if __name__ == "__main__":
    main()
