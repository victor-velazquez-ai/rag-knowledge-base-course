"""rag-4-1: evidencia distante que un ranking plano no reúne."""

from __future__ import annotations

import json
import time

from rag_course.cli import demo_parser
from rag_course.config import OPENAI_EMBEDDING_MODEL
from rag_course.evals.metrics import mrr_at_k, recall_at_k

from ._group2_runtime import capture, hit_json, print_ranking
from ._group2_support import dense_rank, load_chunks, load_embedding_map, load_golden_rows

LESSON_ID = "rag-4-1"
DOCUMENT_ID = "NSH-OPS-410"


def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    chunks = load_chunks()
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    embeddings = load_embedding_map()
    synthesis = [
        row
        for row in load_golden_rows()
        if "synthesis" in str(row["category"]).lower() or "síntesis" in str(row["category"]).lower()
    ]
    if len(synthesis) != 3:
        raise ValueError("El gold set debe contener tres preguntas de síntesis larga/RAPTOR.")

    cases = []
    for row in synthesis:
        hits = dense_rank(
            embeddings[str(row["query_id"])],
            [chunk for chunk in chunks if chunk.document_id == DOCUMENT_ID],
            embeddings,
            tenant_id=str(row["tenant_id"]),
            role=str(row["role"]),
            limit=10,
        )
        gold_ids = set(row["gold_chunk_ids"])
        retrieved = [hit.chunk_id for hit in hits]
        span_coverage = len(gold_ids.intersection(retrieved[:5])) / max(1, len(gold_ids))
        gold_pages = sorted(
            {
                page
                for chunk_id in gold_ids
                if chunk_id in by_id
                for page in range(by_id[chunk_id].page_start, by_id[chunk_id].page_end + 1)
            }
        )
        cases.append(
            {
                "query": row,
                "gold_pages": gold_pages,
                "flat_hits": [hit_json(hit) for hit in hits],
                "recall_at_5": recall_at_k(gold_ids, retrieved, 5),
                "mrr_at_10": mrr_at_k(gold_ids, retrieved, 10),
                "gold_span_coverage_at_5": span_coverage,
            }
        )
    shown = min(
        cases,
        key=lambda case: (
            case["gold_span_coverage_at_5"],
            case["recall_at_5"],
            case["mrr_at_10"],
        ),
    )
    shown_hits = dense_rank(
        embeddings[str(shown["query"]["query_id"])],
        [chunk for chunk in chunks if chunk.document_id == DOCUMENT_ID],
        embeddings,
        tenant_id=str(shown["query"]["tenant_id"]),
        role=str(shown["query"]["role"]),
        limit=10,
    )
    lines = [
        "Chunks planos frente a una pregunta de síntesis distante",
        f"query_id={shown['query']['query_id']} pregunta={shown['query']['question']}",
        f"gold_pages={shown['gold_pages']}",
        f"flat_recall_at_5={shown['recall_at_5']:.4f} flat_mrr_at_10={shown['mrr_at_10']:.4f}",
        f"gold_span_coverage_at_5={shown['gold_span_coverage_at_5']:.4f}",
        *print_ranking("hojas planas", shown_hits, limit=5),
        "resultado="
        + json.dumps(
            {
                "flat_recall_at_5": shown["recall_at_5"],
                "gold_span_coverage_at_5": shown["gold_span_coverage_at_5"],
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
            "gold_span_coverage_at_5": shown["gold_span_coverage_at_5"],
            "gold_page_count": len(shown["gold_pages"]),
            "page_span": max(shown["gold_pages"]) - min(shown["gold_pages"]),
        },
        artifacts={"flat-vs-gold.json": {"document_id": DOCUMENT_ID, "cases": cases}},
        provider="openai",
        model_id=OPENAI_EMBEDDING_MODEL,
        run_extra={"embedding_cache_only": True},
    )


if __name__ == "__main__":
    main()
