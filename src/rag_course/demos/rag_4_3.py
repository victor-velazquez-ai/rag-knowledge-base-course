"""rag-4-3: hojas, collapsed-tree y traversal bajo el mismo gold set."""

from __future__ import annotations

import statistics
import time
from collections.abc import Callable

import psycopg

from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT, OPENAI_EMBEDDING_MODEL
from rag_course.db import database, server_info
from rag_course.raptor.build import load_tree_jsonl, validate_tree
from rag_course.raptor.retrieve import (
    TreeRetrieval,
    postgres_collapsed_tree_search,
    postgres_leaf_search,
    postgres_traversal_search,
    span_coverage_at_k,
)
from rag_course.security.tenancy import TENANT_SCHEMAS

from ._group2_postgres import raw_psycopg_uri
from ._group2_runtime import capture, evaluate_rows, guarded_capture
from ._group2_support import (
    CourseChunk,
    RankedHit,
    load_chunks,
    load_embedding_map,
    load_golden_rows,
)

LESSON_ID = "rag-4-3"
DOCUMENT_ID = "NSH-OPS-410"


def _hits_from_tree(result: TreeRetrieval, chunks: dict[str, CourseChunk]) -> list[RankedHit]:
    ids = [chunk_id for hit in result.hits for chunk_id in hit.source_chunk_ids]
    return [
        RankedHit.from_chunk(chunks[chunk_id])
        for chunk_id in dict.fromkeys(ids)
        if chunk_id in chunks
    ]


@guarded_capture(LESSON_ID)
def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    chunks = {chunk.chunk_id: chunk for chunk in load_chunks() if chunk.document_id == DOCUMENT_ID}
    embeddings = load_embedding_map()
    questions = [
        row
        for row in load_golden_rows()
        if row.get("required_chunk_ids")
        or "synthesis" in str(row["category"]).lower()
        or "síntesis" in str(row["category"]).lower()
    ]
    if not questions:
        raise ValueError("El gold set no contiene preguntas de síntesis RAPTOR.")
    nodes = load_tree_jsonl(ARTIFACTS_ROOT / "raptor" / "tree.jsonl")
    validate_tree(nodes)

    schema = TENANT_SCHEMAS["northstar-health"]
    root_id = validate_tree(nodes).root_id
    with database() as uri, psycopg.connect(raw_psycopg_uri(uri)) as connection:
        strategies: dict[str, Callable[[dict], TreeRetrieval]] = {
            "leaves": lambda row: postgres_leaf_search(
                connection,
                schema,
                DOCUMENT_ID,
                embeddings[str(row["query_id"])],
                tenant_id=str(row["tenant_id"]),
                role=str(row["role"]),
                top_k=5,
            ),
            "collapsed_tree": lambda row: postgres_collapsed_tree_search(
                connection,
                schema,
                DOCUMENT_ID,
                embeddings[str(row["query_id"])],
                tenant_id=str(row["tenant_id"]),
                role=str(row["role"]),
                top_k=5,
            ),
            "traversal": lambda row: postgres_traversal_search(
                connection,
                schema,
                DOCUMENT_ID,
                embeddings[str(row["query_id"])],
                tenant_id=str(row["tenant_id"]),
                role=str(row["role"]),
                root_id=root_id,
                top_k=5,
                beam_width=2,
                max_visited=12,
            ),
        }
        reports = {
            name: evaluate_rows(
                questions,
                lambda row, search=search: _hits_from_tree(search(row), chunks),
            )
            for name, search in strategies.items()
        }
        evidence = []
        for row in questions:
            item = {"query_id": row["query_id"], "strategies": {}}
            for name, search in strategies.items():
                result = search(row)
                required = row.get("required_chunk_ids") or row["gold_chunk_ids"]
                item["strategies"][name] = {
                    "hits": [
                        {
                            "node_id": hit.node_id,
                            "level": hit.level,
                            "score": hit.score,
                            "source_chunk_ids": hit.source_chunk_ids,
                            "source_pages": [page.model_dump() for page in hit.source_pages],
                        }
                        for hit in result.hits
                    ],
                    "visited_node_ids": result.visited_node_ids,
                    "visited_nodes": result.visited_nodes,
                    "context_tokens": result.context_tokens,
                    "span_coverage_at_5": span_coverage_at_k(required, result.hits, k=5),
                }
            evidence.append(item)
        db = server_info()

    coverage = {
        name: {
            "span_coverage_at_5": statistics.fmean(
                item["strategies"][name]["span_coverage_at_5"] for item in evidence
            ),
            "n": len(evidence),
        }
        for name in strategies
    }

    lines = [
        f"RAPTOR retrieval · mismas preguntas de síntesis · n={len(questions)}",
        (
            f"backend=PostgreSQL pgvector · {schema}.raptor_nodes · "
            f"db={db['server_version']} pgvector={db['pgvector_extversion']}"
        ),
        ("strategy          span coverage@5  recall@5  MRR@10  nodes/query  context tokens/query"),
    ]
    for name, report in reports.items():
        aggregate = report["aggregates"]
        results = [item["strategies"][name] for item in evidence]
        nodes_per_query = sum(item["visited_nodes"] for item in results) / len(results)
        tokens_per_query = sum(item["context_tokens"] for item in results) / len(results)
        lines.append(
            f"{name:<17} {coverage[name]['span_coverage_at_5']:<16.4f} "
            f"{aggregate['recall_at_5']:<9.4f} {aggregate['mrr_at_10']:<7.4f} "
            f"{nodes_per_query:<12.2f} {tokens_per_query:.1f}"
        )
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "leaf_recall_at_5": reports["leaves"]["aggregates"]["recall_at_5"],
            "collapsed_recall_at_5": reports["collapsed_tree"]["aggregates"]["recall_at_5"],
            "traversal_recall_at_5": reports["traversal"]["aggregates"]["recall_at_5"],
            "leaf_span_coverage_at_5": coverage["leaves"]["span_coverage_at_5"],
            "collapsed_span_coverage_at_5": coverage["collapsed_tree"]["span_coverage_at_5"],
            "traversal_span_coverage_at_5": coverage["traversal"]["span_coverage_at_5"],
            "synthesis_n": len(questions),
            "traversal_max_visited": 12,
        },
        artifacts={
            "comparison.json": {
                "reports": reports,
                "span_coverage": coverage,
                "evidence": evidence,
            },
            "database.json": db,
        },
        provider="openai",
        model_id=OPENAI_EMBEDDING_MODEL,
        run_extra={
            "embedding_cache_only": True,
            "summary_cache_only": True,
            "raptor_variant": "deterministic-agglomerative",
            "database": db,
            "retrieval_backend": "postgresql-pgvector-raptor-nodes",
        },
    )


if __name__ == "__main__":
    main()
