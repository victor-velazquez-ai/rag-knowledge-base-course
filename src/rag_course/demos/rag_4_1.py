"""rag-4-1: evidencia distante que un ranking plano no reúne."""

from __future__ import annotations

import json
import statistics
import time

import psycopg

from rag_course.cli import demo_parser
from rag_course.config import OPENAI_EMBEDDING_MODEL
from rag_course.db import database, server_info
from rag_course.evals.metrics import mrr_at_k, recall_at_k

from ._group2_postgres import (
    database_inventory,
    dense_pgvector_rank,
    raw_psycopg_uri,
)
from ._group2_runtime import capture, guarded_capture, hit_json, print_ranking
from ._group2_support import RankedHit, load_chunks, load_embedding_map, load_golden_rows

LESSON_ID = "rag-4-1"
DOCUMENT_ID = "NSH-OPS-410"


@guarded_capture(LESSON_ID)
def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    chunks = load_chunks()
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    embeddings = load_embedding_map()
    synthesis = [
        row
        for row in load_golden_rows()
        if row.get("required_chunk_ids")
        or "synthesis" in str(row["category"]).lower()
        or "síntesis" in str(row["category"]).lower()
    ]
    if not synthesis:
        raise ValueError("El gold set debe contener preguntas de síntesis larga/RAPTOR.")

    cases = []
    with database() as uri, psycopg.connect(raw_psycopg_uri(uri)) as connection:
        for row in synthesis:
            hits = dense_pgvector_rank(
                connection,
                row,
                embeddings[str(row["query_id"])],
                limit=10,
                document_id=DOCUMENT_ID,
            )
            gold_ids = set(row["gold_chunk_ids"])
            required_ids = set(row.get("required_chunk_ids") or row["gold_chunk_ids"])
            retrieved = [hit.chunk_id for hit in hits]
            span_coverage = len(required_ids.intersection(retrieved[:5])) / max(
                1, len(required_ids)
            )
            gold_pages = sorted(
                {
                    page
                    for chunk_id in required_ids
                    if chunk_id in by_id
                    for page in range(by_id[chunk_id].page_start, by_id[chunk_id].page_end + 1)
                }
            )
            cases.append(
                {
                    "query": row,
                    "required_chunk_ids": sorted(required_ids),
                    "gold_pages": gold_pages,
                    "flat_hits": [hit_json(hit) for hit in hits],
                    "recall_at_5": recall_at_k(gold_ids, retrieved, 5),
                    "mrr_at_10": mrr_at_k(gold_ids, retrieved, 10),
                    "span_coverage_at_5": span_coverage,
                }
            )
        db = {**server_info(), **database_inventory(connection)}
    shown = cases[0]
    shown_hits = [RankedHit(**item) for item in shown["flat_hits"]]
    lines = [
        "Chunks planos frente a una pregunta de síntesis distante",
        (
            "caso mostrado=primera pregunta de síntesis en el eval congelado; "
            "sin selección por resultado"
        ),
        "backend=PostgreSQL + pgvector exacto; filtro de tenant/ACL/documento en SQL",
        f"db={db['server_version']} pgvector={db['pgvector_extversion']}",
        f"query_id={shown['query']['query_id']} pregunta={shown['query']['question']}",
        f"gold_pages={shown['gold_pages']}",
        f"flat_recall_at_5={shown['recall_at_5']:.4f} flat_mrr_at_10={shown['mrr_at_10']:.4f}",
        f"span_coverage_at_5={shown['span_coverage_at_5']:.4f} n={len(cases)}",
        *print_ranking("hojas planas", shown_hits, limit=5),
        "resultado="
        + json.dumps(
            {
                "flat_recall_at_5": shown["recall_at_5"],
                "span_coverage_at_5": shown["span_coverage_at_5"],
                "mean_span_coverage_at_5": statistics.fmean(
                    case["span_coverage_at_5"] for case in cases
                ),
                "n": len(cases),
                "distant_pages": shown["gold_pages"],
            },
            ensure_ascii=False,
        ),
    ]
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "flat_recall_at_5": shown["recall_at_5"],
            "flat_mrr_at_10": shown["mrr_at_10"],
            "span_coverage_at_5": shown["span_coverage_at_5"],
            "mean_span_coverage_at_5": statistics.fmean(
                case["span_coverage_at_5"] for case in cases
            ),
            "synthesis_n": len(cases),
            "gold_page_count": len(shown["gold_pages"]),
            "page_span": max(shown["gold_pages"]) - min(shown["gold_pages"]),
        },
        artifacts={"flat-vs-gold.json": {"document_id": DOCUMENT_ID, "cases": cases}},
        provider="openai",
        model_id=OPENAI_EMBEDDING_MODEL,
        run_extra={
            "embedding_cache_only": True,
            "database": db,
            "retrieval_backend": "postgresql-pgvector-exact",
        },
    )


if __name__ == "__main__":
    main()
