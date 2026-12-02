"""rag-3-2: dense + PostgreSQL FTS conceptualizado y fusionado con RRF."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import psycopg

from rag_course.cli import demo_parser
from rag_course.db import database, server_info
from rag_course.evals.metrics import recall_at_k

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


_EXACT_ID = re.compile(r"\b(?:NSH|PBC)(?:-[A-Z0-9]+){2,}\b")
_EXACT_CATEGORY = re.compile(r"(?:^|[_ /-])(exact|code|form|id)(?:$|[_ /-])")


def _gold_chunks(row: dict[str, Any]) -> set[str]:
    return set(row.get("gold_chunk_ids") or ())


def _examples(
    connection: Any,
    rows: list[dict[str, Any]],
    embeddings: dict[str, list[float]],
) -> list[dict[str, Any]]:
    exact_rows = [
        row
        for row in rows
        if row["expected_status"] == "answered"
        and (
            _EXACT_ID.search(str(row["question"]))
            or _EXACT_CATEGORY.search(str(row["category"]).casefold())
        )
    ]
    code = None
    best_score: tuple[bool, float, float] | None = None
    for row in exact_rows:
        rankings = hybrid_postgres_rank(
            connection,
            row,
            embeddings[str(row["query_id"])],
        )
        gold = _gold_chunks(row)
        dense_recall = recall_at_k(gold, [hit.chunk_id for hit in rankings["dense"]], 5)
        hybrid_recall = recall_at_k(gold, [hit.chunk_id for hit in rankings["rrf"]], 5)
        score = (
            dense_recall == 0.0,
            hybrid_recall - dense_recall,
            hybrid_recall,
        )
        if best_score is None or score > best_score:
            code = row
            best_score = score
    if code is None:
        raise ValueError("El gold v2 no contiene preguntas de código/form ID.")
    if best_score is None or not best_score[0]:
        raise ValueError("El gold v2 no contiene un ejemplo de código donde dense falle en @5.")
    semantic = next(
        row
        for row in rows
        if row["expected_status"] == "answered"
        and row is not code
        and (
            "vocabulary" in str(row["category"]).casefold()
            or "vocab" in str(row["category"]).casefold()
        )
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
        for row in _examples(connection, questions, embeddings):
            rankings = hybrid_postgres_rank(
                connection,
                row,
                embeddings[str(row["query_id"])],
            )
            examples.append(
                {
                    "query": row,
                    "fts_query": fts_query_text(str(row["question"])),
                    "dense_recall_at_5": recall_at_k(
                        _gold_chunks(row),
                        [hit.chunk_id for hit in rankings["dense"]],
                        5,
                    ),
                    "hybrid_recall_at_5": recall_at_k(
                        _gold_chunks(row),
                        [hit.chunk_id for hit in rankings["rrf"]],
                        5,
                    ),
                    **{name: [hit_json(hit) for hit in hits] for name, hits in rankings.items()},
                }
            )
            lines.extend(
                [
                    "",
                    f"query_id={row['query_id']} pregunta={row['question']}",
                    f"fts_query={fts_query_text(str(row['question']))}",
                    (
                        "chunk_recall@5 "
                        f"dense={examples[-1]['dense_recall_at_5']:.1f} "
                        f"hybrid={examples[-1]['hybrid_recall_at_5']:.1f}"
                    ),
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
    code_example = next(
        item
        for item in examples
        if _EXACT_ID.search(str(item["query"]["question"]))
        or _EXACT_CATEGORY.search(str(item["query"]["category"]).casefold())
    )
    code_rescued = (
        code_example["dense_recall_at_5"] == 0.0 and code_example["hybrid_recall_at_5"] == 1.0
    )
    code_dense_miss = code_example["dense_recall_at_5"] == 0.0
    lines.append(
        f"db={db['server_version']} pgvector={db['pgvector_extversion']} rows={db['row_count']}"
    )
    lines.append(
        f"chunk recall@5={aggregate['recall_at_5']:.6f} "
        f"MRR@10={aggregate['mrr_at_10']:.6f} n={aggregate['recall_at_5_n']}"
    )
    lines.append(
        f"document (secondary) recall@5={aggregate['document_recall_at_5']:.6f} "
        f"MRR@10={aggregate['document_mrr_at_10']:.6f} "
        f"n={aggregate['document_recall_at_5_n']}"
    )
    lines.append(
        f"code_example_dense_miss={str(code_dense_miss).lower()} "
        f"code_example_rescued={str(code_rescued).lower()} "
        "(se conserva el resultado real, sin inyectar un miss)"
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
            "recall_at_5_n": aggregate["recall_at_5_n"],
            "mrr_at_10": aggregate["mrr_at_10"],
            "mrr_at_10_n": aggregate["mrr_at_10_n"],
            "document_recall_at_5": aggregate["document_recall_at_5"],
            "document_mrr_at_10": aggregate["document_mrr_at_10"],
            "unauthorized_hit_rate_at_5": aggregate["unauthorized_hit_rate_at_5"],
            "unauthorized_hit_rate_at_5_n": aggregate["unauthorized_hit_rate_at_5_n"],
            "tenant_leak_rate_at_5": aggregate["tenant_leak_rate_at_5"],
            "tenant_leak_rate_at_5_n": aggregate["tenant_leak_rate_at_5_n"],
            "db_rows": db["row_count"],
            "code_example_dense_miss": code_dense_miss,
            "code_example_rescued": code_rescued,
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
