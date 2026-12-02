"""rag-3-4: reescritura acotada, pregunta original preservada y fusión visible."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from fastembed.rerank.cross_encoder import TextCrossEncoder

from rag_course.budget import OpenAILedger, budgeted_openai_chat, budgeted_openai_embeddings
from rag_course.cli import demo_parser
from rag_course.config import CACHE_ROOT, OPENAI_CHAT_MODEL
from rag_course.evals.metrics import mrr_at_k, recall_at_k
from rag_course.retrieval.rewrite import bounded_queries, parse_rewrites, rewrite_messages

from ._group2_runtime import capture, evaluate_rows, hit_json, print_ranking
from ._group2_support import (
    RankedHit,
    dense_rank,
    load_chunks,
    load_embedding_map,
    load_golden_rows,
    rrf_fuse,
)
from .rag_3_3 import MODEL_ID as RERANKER_MODEL_ID
from .rag_3_3 import _rerank

LESSON_ID = "rag-3-4"


def _parse_queries(content: Any, original: str) -> list[str]:
    parsed = parse_rewrites(content)
    queries = bounded_queries(original, parsed.queries)
    if len(queries) < 2:
        raise ValueError("La reescritura no produjo una consulta alternativa válida.")
    return queries


def _generate_cases(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], float]:
    cases: list[dict[str, Any]] = []
    cost = 0.0
    for row in rows:
        chat = budgeted_openai_chat(
            rewrite_messages(str(row["question"])),
            lesson_id=LESSON_ID,
            max_output_tokens=192,
            lesson_cap_usd=0.02,
        )
        queries = _parse_queries(chat.content, str(row["question"]))
        embedded = budgeted_openai_embeddings(
            queries[1:],
            lesson_id=LESSON_ID,
            lesson_cap_usd=0.02,
        )
        cost += chat.cost_usd + embedded.cost_usd
        cases.append(
            {
                "query_id": row["query_id"],
                "queries": queries,
                "rewrite_vectors": embedded.vectors,
                "chat_request_hash": chat.request_hash,
                "embedding_request_hash": embedded.request_hash,
                "cache_hit": chat.cache_hit and embedded.cache_hit,
                "model_id": chat.model_id,
                "cost_usd": chat.cost_usd + embedded.cost_usd,
                "raw_content": chat.content,
            }
        )
    return cases, cost


def _load_or_generate(
    rows: list[dict[str, Any]], *, offline: bool
) -> tuple[list[dict[str, Any]], float]:
    path = Path("artifacts/captures/rag-3-4/rewrites.json")
    if offline:
        if not path.exists():
            raise FileNotFoundError("No existe rewrites.json; produce la caché OpenAI una vez.")
        return json.loads(path.read_text(encoding="utf-8"))["cases"], 0.0
    return _generate_cases(rows)


def _multi_query(
    row: dict[str, Any],
    case: dict[str, Any],
    chunks: list[Any],
    embeddings: dict[str, list[float]],
    *,
    limit: int = 12,
) -> list[RankedHit]:
    rankings: list[list[RankedHit]] = []
    vectors = [embeddings[str(row["query_id"])], *case["rewrite_vectors"]]
    for vector in vectors:
        rankings.append(
            dense_rank(
                vector,
                chunks,
                embeddings,
                tenant_id=str(row["tenant_id"]),
                role=str(row["role"]),
                limit=limit,
            )
        )
    return rrf_fuse(rankings, limit=limit)


def main() -> None:
    args = demo_parser(LESSON_ID, accepts_provider=True).parse_args()
    if args.provider not in (None, "openai"):
        raise ValueError("rag-3-4 usa OpenAI para reescrituras tipadas.")
    started = time.perf_counter()
    chunks = load_chunks()
    embeddings = load_embedding_map()
    questions = load_golden_rows()
    selected = [
        row
        for row in questions
        if "rewrit" in str(row["category"]).lower() or "distractor" in str(row["category"]).lower()
    ][:2]
    if len(selected) != 2:
        raise ValueError("El gold set debe contener dos casos de rewriting útil/distractor.")
    cases, openai_cost = _load_or_generate(selected, offline=args.offline)
    ledger = OpenAILedger().snapshot()
    openai_cost = sum(
        float(call.get("cost_usd", 0.0))
        for call in ledger["calls"]
        if call.get("lesson_id") == LESSON_ID
    )
    cases_by_id = {str(case["query_id"]): case for case in cases}

    encoder = TextCrossEncoder(
        model_name=RERANKER_MODEL_ID,
        cache_dir=str(CACHE_ROOT / "fastembed"),
        threads=2,
        providers=["CPUExecutionProvider"],
    )

    def ranked(row: dict[str, Any]) -> list[RankedHit]:
        case = cases_by_id.get(str(row["query_id"]))
        candidates = (
            _multi_query(row, case, chunks, embeddings)
            if case
            else dense_rank(
                embeddings[str(row["query_id"])],
                chunks,
                embeddings,
                tenant_id=str(row["tenant_id"]),
                role=str(row["role"]),
                limit=12,
            )
        )
        return _rerank(encoder, str(row["question"]), candidates)

    report = evaluate_rows(questions, ranked)
    evidence: list[dict[str, Any]] = []
    lines = [
        "Query rewriting acotado · original + dos alternativas · una ronda",
        "retrieval_backend=numpy-exact-cache (aislado para medir solo la reescritura)",
    ]
    for row in selected:
        case = cases_by_id[str(row["query_id"])]
        before = _rerank(
            encoder,
            str(row["question"]),
            dense_rank(
                embeddings[str(row["query_id"])],
                chunks,
                embeddings,
                tenant_id=str(row["tenant_id"]),
                role=str(row["role"]),
                limit=12,
            ),
        )
        after = ranked(row)
        gold = set(row["gold_chunk_ids"])
        before_metrics = {
            "recall_at_5": recall_at_k(gold, [hit.chunk_id for hit in before], 5),
            "mrr_at_10": mrr_at_k(gold, [hit.chunk_id for hit in before], 10),
        }
        after_metrics = {
            "recall_at_5": recall_at_k(gold, [hit.chunk_id for hit in after], 5),
            "mrr_at_10": mrr_at_k(gold, [hit.chunk_id for hit in after], 10),
        }
        delta = after_metrics["mrr_at_10"] - before_metrics["mrr_at_10"]
        evidence.append(
            {
                "query": row,
                "queries": case["queries"],
                "before": [hit_json(hit) for hit in before],
                "after": [hit_json(hit) for hit in after],
                "before_metrics": before_metrics,
                "after_metrics": after_metrics,
                "mrr_delta": delta,
            }
        )
        lines.extend(
            [
                "",
                f"query_id={row['query_id']} original={row['question']}",
                "consultas=" + json.dumps(case["queries"], ensure_ascii=False),
                (
                    f"mrr_before={before_metrics['mrr_at_10']:.4f} "
                    f"mrr_after={after_metrics['mrr_at_10']:.4f} delta={delta:+.4f}"
                ),
                *print_ranking("before", before, limit=5),
                *print_ranking("after multi-query", after, limit=5),
            ]
        )
    aggregate = report["aggregates"]
    improved_cases = sum(item["mrr_delta"] > 0 for item in evidence)
    lines.append("agregados=" + json.dumps(aggregate, ensure_ascii=False, sort_keys=True))
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "improved_cases": improved_cases,
            "non_improved_cases": len(evidence) - improved_cases,
            "max_rewrite_rounds": 1,
            "mrr_at_10": aggregate["mrr_at_10"],
            "openai_cost_usd": round(openai_cost, 10),
        },
        artifacts={
            "rewrites.json": {"cases": cases},
            "rankings.json": {"cases": evidence},
            "eval.json": report,
        },
        provider="openai",
        model_id=OPENAI_CHAT_MODEL,
        run_extra={
            "reranker_model_id": RERANKER_MODEL_ID,
            "retrieval_backend": "numpy-exact-cache",
            "rewrite_stage_isolated_from_backend_change": True,
        },
        command_args=("--provider", args.provider) if args.provider else (),
    )


if __name__ == "__main__":
    main()
