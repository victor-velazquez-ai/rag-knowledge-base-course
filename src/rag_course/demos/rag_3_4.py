"""rag-3-4: rewrites acotados sobre retrieval híbrido real en PostgreSQL."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import psycopg
from fastembed.rerank.cross_encoder import TextCrossEncoder

from rag_course.budget import budgeted_openai_chat, budgeted_openai_embeddings
from rag_course.cli import demo_parser
from rag_course.config import CACHE_ROOT, OPENAI_CHAT_MODEL
from rag_course.db import database, server_info, wait_for_memory
from rag_course.evals.metrics import mrr_at_k, recall_at_k
from rag_course.retrieval.rewrite import bounded_queries, parse_rewrites, rewrite_messages

from ._group2_postgres import (
    database_inventory,
    hybrid_postgres_rank,
    raw_psycopg_uri,
)
from ._group2_runtime import capture, evaluate_rows, guarded_capture, hit_json, print_ranking
from ._group2_support import RankedHit, load_embedding_map, load_golden_rows, rrf_fuse
from .rag_3_3 import MODEL_ID as RERANKER_MODEL_ID
from .rag_3_3 import QUALITY_SHORTLIST_K, _rerank

LESSON_ID = "rag-3-4"


def _parse_queries(content: Any, original: str) -> list[str]:
    parsed = parse_rewrites(content)
    queries = bounded_queries(original, parsed.queries)
    if len(queries) < 2:
        raise ValueError("La reescritura no produjo una consulta alternativa válida.")
    return queries


def _is_ambiguous(row: dict[str, Any]) -> bool:
    category = str(row["category"]).casefold()
    return "ambiguous" in category or "underspecified" in category


def _generate_cases(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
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
        cases.append(
            {
                "query_id": row["query_id"],
                "queries": queries,
                "rewrite_vectors": embedded.vectors,
                "chat_request_hash": chat.request_hash,
                "embedding_request_hash": embedded.request_hash,
                "chat_cache_hit": chat.cache_hit,
                "embedding_cache_hit": embedded.cache_hit,
                "model_id": chat.model_id,
                "cost_usd": chat.cost_usd + embedded.cost_usd,
                "raw_content": chat.content,
            }
        )
    return cases


def _load_or_generate(
    rows: list[dict[str, Any]],
    *,
    offline: bool,
    capture_dir: Path,
) -> list[dict[str, Any]]:
    path = capture_dir / "rewrites.json"
    if offline:
        if not path.exists():
            raise FileNotFoundError(
                "No existe rewrites.json actual; produce primero la captura live."
            )
        cases = list(json.loads(path.read_text(encoding="utf-8"))["cases"])
        if [case["query_id"] for case in cases] != [row["query_id"] for row in rows]:
            raise ValueError("La caché de rewrites no corresponde al gold actual.")
        return cases
    return _generate_cases(rows)


def _hybrid(
    connection: Any,
    row: dict[str, Any],
    vector: list[float],
    *,
    query: str | None = None,
) -> list[RankedHit]:
    return hybrid_postgres_rank(
        connection,
        row,
        vector,
        query=query,
        limit=QUALITY_SHORTLIST_K,
    )["rrf"]


def _multi_query(
    connection: Any,
    row: dict[str, Any],
    case: dict[str, Any],
    embeddings: dict[str, list[float]],
) -> list[RankedHit]:
    vectors = [embeddings[str(row["query_id"])], *case["rewrite_vectors"]]
    rankings = [
        _hybrid(connection, row, vector, query=query)
        for query, vector in zip(case["queries"], vectors, strict=True)
    ]
    return rrf_fuse(rankings, limit=QUALITY_SHORTLIST_K)


@guarded_capture(LESSON_ID)
def main() -> None:
    args = demo_parser(LESSON_ID, accepts_provider=True).parse_args()
    if args.provider not in (None, "openai"):
        raise ValueError("rag-3-4 usa OpenAI para reescrituras tipadas.")
    started = time.perf_counter()
    embeddings = load_embedding_map()
    questions = load_golden_rows()
    selected = [row for row in questions if _is_ambiguous(row)]
    if not selected:
        raise ValueError("El gold debe contener preguntas ambiguous/underspecified.")
    cases = _load_or_generate(selected, offline=args.offline, capture_dir=args.capture_dir)
    cases_by_id = {str(case["query_id"]): case for case in cases}
    openai_cost = sum(float(case["cost_usd"]) for case in cases)

    wait_for_memory()
    encoder = TextCrossEncoder(
        model_name=RERANKER_MODEL_ID,
        cache_dir=str(CACHE_ROOT / "fastembed"),
        threads=2,
        providers=["CPUExecutionProvider"],
    )

    with database() as uri, psycopg.connect(raw_psycopg_uri(uri)) as connection:

        def baseline(row: dict[str, Any]) -> list[RankedHit]:
            return _rerank(
                encoder,
                str(row["question"]),
                _hybrid(connection, row, embeddings[str(row["query_id"])]),
            )

        def ranked(row: dict[str, Any]) -> list[RankedHit]:
            case = cases_by_id.get(str(row["query_id"]))
            candidates = (
                _multi_query(connection, row, case, embeddings)
                if case is not None
                else _hybrid(connection, row, embeddings[str(row["query_id"])])
            )
            return _rerank(encoder, str(row["question"]), candidates)

        baseline_report = evaluate_rows(questions, baseline)
        report = evaluate_rows(questions, ranked)
        evidence: list[dict[str, Any]] = []
        for row in selected:
            case = cases_by_id[str(row["query_id"])]
            before = baseline(row)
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
            evidence.append(
                {
                    "query": row,
                    "queries": case["queries"],
                    "before": [hit_json(hit) for hit in before],
                    "after": [hit_json(hit) for hit in after],
                    "before_metrics": before_metrics,
                    "after_metrics": after_metrics,
                    "mrr_delta": after_metrics["mrr_at_10"] - before_metrics["mrr_at_10"],
                }
            )
        db = {**server_info(), **database_inventory(connection)}

    aggregate = report["aggregates"]
    baseline_aggregate = baseline_report["aggregates"]
    improved_cases = sum(item["mrr_delta"] > 0 for item in evidence)
    lines = [
        "Query rewriting acotado · original + máximo dos alternativas · una ronda",
        "retrieval_backend=PostgreSQL pgvector + FTS + RRF; tenant/ACL antes del ranking",
        f"db={db['server_version']} pgvector={db['pgvector_extversion']}",
    ]
    for item in evidence:
        row = item["query"]
        lines.extend(
            [
                "",
                f"query_id={row['query_id']} original={row['question']}",
                "consultas=" + json.dumps(item["queries"], ensure_ascii=False),
                (
                    f"mrr_before={item['before_metrics']['mrr_at_10']:.4f} "
                    f"mrr_after={item['after_metrics']['mrr_at_10']:.4f} "
                    f"delta={item['mrr_delta']:+.4f}"
                ),
                *print_ranking(
                    "before: hybrid + cross-encoder",
                    [RankedHit(**hit) for hit in item["before"]],
                    limit=5,
                ),
                *print_ranking(
                    "after: + multi-query",
                    [RankedHit(**hit) for hit in item["after"]],
                    limit=5,
                ),
            ]
        )
    lines.extend(
        [
            (
                "chunk_MRR@10 "
                f"before={baseline_aggregate['mrr_at_10']:.6f} "
                f"after={aggregate['mrr_at_10']:.6f} "
                f"delta={aggregate['mrr_at_10'] - baseline_aggregate['mrr_at_10']:+.6f} "
                f"n={aggregate['mrr_at_10_n']}"
            ),
            (
                "document_secondary_MRR@10 "
                f"before={baseline_aggregate['document_mrr_at_10']:.6f} "
                f"after={aggregate['document_mrr_at_10']:.6f} "
                f"n={aggregate['document_mrr_at_10_n']}"
            ),
            (
                f"ambiguous_n={len(selected)} improved={improved_cases} "
                f"not_improved={len(evidence) - improved_cases}"
            ),
        ]
    )
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "ambiguous_n": len(selected),
            "improved_cases": improved_cases,
            "non_improved_cases": len(evidence) - improved_cases,
            "max_rewrite_rounds": 1,
            "before_mrr_at_10": baseline_aggregate["mrr_at_10"],
            "after_mrr_at_10": aggregate["mrr_at_10"],
            "mrr_at_10_n": aggregate["mrr_at_10_n"],
            "before_document_mrr_at_10": baseline_aggregate["document_mrr_at_10"],
            "after_document_mrr_at_10": aggregate["document_mrr_at_10"],
            "mrr_delta": aggregate["mrr_at_10"] - baseline_aggregate["mrr_at_10"],
            "openai_cost_usd": round(openai_cost, 10),
        },
        artifacts={
            "rewrites.json": {"cases": cases},
            "rankings.json": {"cases": evidence},
            "eval.json": report,
            "baseline-eval.json": baseline_report,
            "database.json": db,
        },
        provider="openai",
        model_id=str(cases[0].get("model_id", OPENAI_CHAT_MODEL)),
        run_extra={
            "database": db,
            "reranker_model_id": RERANKER_MODEL_ID,
            "retrieval_backend": "postgresql-pgvector-fts-rrf",
            "authorization": "sql-prefilter-tenant-and-role",
            "rewrite_scope": "frozen-ambiguous-questions-only",
        },
        command_args=("--provider", args.provider) if args.provider else (),
    )


if __name__ == "__main__":
    main()
