"""rag-4-3: hojas, collapsed-tree y traversal bajo el mismo gold set."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence

from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT
from rag_course.raptor.build import load_tree_jsonl, validate_tree
from rag_course.raptor.retrieve import (
    TreeRetrieval,
    collapsed_tree_search,
    leaf_search,
    traversal_search,
)

from ._group2_runtime import capture, evaluate_rows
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


def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    chunks = {chunk.chunk_id: chunk for chunk in load_chunks() if chunk.document_id == DOCUMENT_ID}
    embeddings = load_embedding_map()
    questions = [
        row
        for row in load_golden_rows()
        if "synthesis" in str(row["category"]).lower() or "síntesis" in str(row["category"]).lower()
    ]
    nodes = load_tree_jsonl(ARTIFACTS_ROOT / "raptor" / "tree.jsonl")
    validate_tree(nodes)

    strategies: dict[str, Callable[[Sequence[float]], TreeRetrieval]] = {
        "leaves": lambda vector: leaf_search(vector, nodes, top_k=5),
        "collapsed_tree": lambda vector: collapsed_tree_search(vector, nodes, top_k=5),
        "traversal": lambda vector: traversal_search(
            vector,
            nodes,
            top_k=5,
            beam_width=2,
            max_visited=12,
        ),
    }
    reports = {
        name: evaluate_rows(
            questions,
            lambda row, search=search: _hits_from_tree(
                search(embeddings[str(row["query_id"])]), chunks
            ),
        )
        for name, search in strategies.items()
    }
    evidence = []
    for row in questions:
        item = {"query_id": row["query_id"], "strategies": {}}
        for name, search in strategies.items():
            result = search(embeddings[str(row["query_id"])])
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
            }
        evidence.append(item)

    lines = [
        "RAPTOR retrieval · mismas tres preguntas de síntesis",
        "strategy          recall@5  MRR@10  nodes/query  context tokens/query",
    ]
    for name, report in reports.items():
        aggregate = report["aggregates"]
        results = [item["strategies"][name] for item in evidence]
        nodes_per_query = sum(item["visited_nodes"] for item in results) / len(results)
        tokens_per_query = sum(item["context_tokens"] for item in results) / len(results)
        lines.append(
            f"{name:<17} {aggregate['recall_at_5']:<9.4f} {aggregate['mrr_at_10']:<7.4f} "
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
            "traversal_max_visited": 12,
        },
        artifacts={"comparison.json": {"reports": reports, "evidence": evidence}},
        run_extra={
            "embedding_cache_only": True,
            "summary_cache_only": True,
            "raptor_variant": "deterministic-agglomerative",
        },
    )


if __name__ == "__main__":
    main()
