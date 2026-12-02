"""rag-3-3: cross-encoder y listwise sobre el mismo shortlist híbrido."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import psycopg
from fastembed.rerank.cross_encoder import TextCrossEncoder

from rag_course.budget import budgeted_openai_chat
from rag_course.cli import demo_parser
from rag_course.config import CACHE_ROOT, DATA_ROOT, OPENAI_CHAT_MODEL
from rag_course.db import database, server_info, wait_for_memory
from rag_course.manifests import sha256_file
from rag_course.retrieval.models import RetrievalCandidate
from rag_course.retrieval.rerank import (
    cross_encoder_rerank,
    listwise_messages,
    parse_listwise,
)

from ._group2_postgres import (
    database_inventory,
    hybrid_postgres_rank,
    raw_psycopg_uri,
)
from ._group2_runtime import capture, evaluate_rows, guarded_capture, hit_json, print_ranking
from ._group2_support import RankedHit, load_embedding_map, load_golden_rows

LESSON_ID = "rag-3-3"
MODEL_ID = "Xenova/ms-marco-MiniLM-L-6-v2"
QUALITY_SHORTLIST_K = 10
BENCHMARK_SHORTLIST_K = 12
LISTWISE_PASSAGE_CHARS = 1400
HARDWARE_FOOTPRINT_PATH = Path("artifacts/benchmarks/cross-encoder-12-v3.json")
SANITY_PATH = Path("artifacts/benchmarks/cross-encoder-sanity-v3.json")

# Display-only vocabulary probes. These are not eval questions.
POLICY_WORDING_PROBE = "How many paid time off days do full-time employees receive per year?"
ACRONYM_WORDING_PROBE = "how many PTO days per year"


def _as_candidate(hit: RankedHit) -> RetrievalCandidate:
    return RetrievalCandidate(
        chunk_id=hit.chunk_id,
        document_id=hit.document_id,
        tenant_id=hit.tenant_id,
        text=hit.page_content,
        embed_text=hit.embed_text or hit.page_content,
        page_start=hit.page_start,
        page_end=hit.page_end,
        dense_score=hit.dense_score,
        lexical_score=hit.lexical_score,
        rrf_score=hit.rrf_score,
    )


def _rerank(encoder: TextCrossEncoder, query: str, hits: list[RankedHit]) -> list[RankedHit]:
    reranked = cross_encoder_rerank(query, [_as_candidate(hit) for hit in hits], encoder=encoder)
    by_id = {hit.chunk_id: hit for hit in hits}
    return [
        replace(by_id[candidate.chunk_id], rerank_score=candidate.rerank_score)
        for candidate in reranked
    ]


def _text_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        pieces = []
        for item in content:
            if isinstance(item, str):
                pieces.append(item)
            elif isinstance(item, dict):
                pieces.append(str(item.get("text") or item.get("content") or ""))
        return "\n".join(pieces)
    return str(content)


def _load_hardware_footprint() -> dict[str, Any]:
    """Carga la medición v3 producida antes de la captura de la lección."""
    measured = json.loads(HARDWARE_FOOTPRINT_PATH.read_text(encoding="utf-8"))
    corpus_hash = json.loads((DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8"))[
        "corpus_hash"
    ]
    eval_hash = sha256_file(DATA_ROOT / "eval" / "golden.jsonl")
    if (
        measured.get("model_id") != MODEL_ID
        or measured.get("candidate_count") != BENCHMARK_SHORTLIST_K
        or measured.get("warm_repetitions") != 30
        or measured.get("corpus_hash") != corpus_hash
        or measured.get("eval_hash") != eval_hash
    ):
        raise ValueError("La huella no coincide con el benchmark v3 de 12 candidatos.")
    if measured.get("cross_encoder_input") != "query-vs-page_content-passage":
        raise ValueError("La huella v3 no usa passage text como entrada del cross-encoder.")
    return {
        **measured,
        "measurement_reused": True,
        "reused_reason": "measured earlier in v3 under the shared heavy lock",
    }


def _load_sanity_check() -> dict[str, Any]:
    report = json.loads(SANITY_PATH.read_text(encoding="utf-8"))
    corpus_hash = json.loads((DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8"))[
        "corpus_hash"
    ]
    eval_hash = sha256_file(DATA_ROOT / "eval" / "golden.jsonl")
    if report.get("model_id") != MODEL_ID:
        raise ValueError("La sanity check no usa el cross-encoder aprobado.")
    if report.get("corpus_hash") != corpus_hash or report.get("eval_hash") != eval_hash:
        raise ValueError("La sanity check no corresponde al corpus/eval v3 actual.")
    contract = report.get("input_contract") or {}
    if contract.get("right") != "page_content passage text" or contract.get(
        "embedding_context_used"
    ):
        raise ValueError("La sanity check no usó pares query/passage text.")
    if report.get("pair_count") != 3 or not report.get("all_separated"):
        raise ValueError("La sanity check debe separar los tres pares gold/unrelated.")
    return report


def _vocabulary_probe(encoder: Any, sanity: dict[str, Any]) -> dict[str, Any]:
    q01 = next(case for case in sanity["cases"] if case["query_id"] == "q01")
    if q01["unrelated_document_id"] != "NSH-FAC-120":
        raise ValueError("La sonda de vocabulario requiere el pasaje FAC-RED predeclarado.")
    phrasings = (
        ("frozen_eval", str(q01["question"])),
        ("policy_wording_probe", POLICY_WORDING_PROBE),
        ("acronym_wording_probe", ACRONYM_WORDING_PROBE),
    )
    passages = [str(q01["gold_passage"]), str(q01["unrelated_passage"])]
    rows = []
    for label, query in phrasings:
        scores = [float(score) for score in encoder.rerank(query, passages)]
        if len(scores) != 2:
            raise RuntimeError("La sonda esperaba exactamente dos scores del cross-encoder.")
        rows.append(
            {
                "phrasing_label": label,
                "query": query,
                "gold_score": scores[0],
                "unrelated_score": scores[1],
                "margin": scores[0] - scores[1],
            }
        )
    return {
        "note": "Display-only vocabulary probe; not part of eval metrics.",
        "model_id": MODEL_ID,
        "input_contract": "query-vs-page_content-passage",
        "gold_chunk_id": q01["gold_chunk_id"],
        "unrelated_chunk_id": q01["unrelated_chunk_id"],
        "phrasings": rows,
    }


def _format_vocabulary_probe(probe: dict[str, Any]) -> list[str]:
    lines = ["sonda de vocabulario (no es parte del eval)"]
    for row in probe["phrasings"]:
        lines.append(
            f"  {row['phrasing_label']} gold_raw={row['gold_score']:+.6f} "
            f"unrelated_raw={row['unrelated_score']:+.6f} margin={row['margin']:+.6f}"
        )
    return lines


def _ordered_hits(hits: list[RankedHit], order: list[str]) -> list[RankedHit]:
    by_id = {hit.chunk_id: hit for hit in hits}
    if set(by_id) != set(order):
        raise ValueError("El ranking listwise no conserva el shortlist PostgreSQL.")
    return [by_id[chunk_id] for chunk_id in order]


def _load_listwise(capture_dir: Path) -> list[dict[str, Any]]:
    path = capture_dir / "listwise.json"
    if not path.exists():
        raise FileNotFoundError("No existe listwise.json actual; produce primero la captura live.")
    return list(json.loads(path.read_text(encoding="utf-8"))["cases"])


def _listwise_cases(
    rows: list[dict[str, Any]],
    candidates: dict[str, list[RankedHit]],
    *,
    offline: bool,
    capture_dir: Path,
) -> list[dict[str, Any]]:
    if offline:
        cases = _load_listwise(capture_dir)
        for case in cases:
            current = [hit.chunk_id for hit in candidates[str(case["query_id"])]]
            if current != case["candidate_chunk_ids"]:
                raise ValueError("La caché listwise no corresponde al shortlist actual.")
        return cases

    cases: list[dict[str, Any]] = []
    for row in rows:
        query_id = str(row["query_id"])
        hits = candidates[query_id]
        if not hits:
            cases.append(
                {
                    "query_id": query_id,
                    "candidate_chunk_ids": [],
                    "ordered_chunk_ids": [],
                    "skipped": "empty_authorized_shortlist",
                    "cost_usd": 0.0,
                }
            )
            continue
        allowed = [hit.chunk_id for hit in hits]
        base_messages = listwise_messages(
            str(row["question"]),
            [_as_candidate(hit) for hit in hits],
            max_passage_chars=LISTWISE_PASSAGE_CHARS,
        )
        attempts: list[dict[str, Any]] = []
        result = None
        ranking = None
        for attempt in range(3):
            messages = list(base_messages)
            if attempt:
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Repair attempt {attempt}/2. Return exactly these IDs once each, "
                            "with no substitutions: " + json.dumps(allowed, ensure_ascii=False)
                        ),
                    }
                )
            result = budgeted_openai_chat(
                messages,
                lesson_id=LESSON_ID,
                max_output_tokens=512,
                lesson_cap_usd=0.03,
            )
            attempt_record = {
                "attempt": attempt + 1,
                "request_hash": result.request_hash,
                "cache_hit": result.cache_hit,
                "cost_usd": result.cost_usd,
            }
            try:
                ranking = parse_listwise(result.content, allowed)
            except ValueError as exc:
                attempt_record["validation_error"] = str(exc)
                attempts.append(attempt_record)
                continue
            attempts.append(attempt_record)
            break
        if result is None or ranking is None:
            raise ValueError("Listwise no conservó el shortlist tras dos retries.")
        cases.append(
            {
                "query_id": query_id,
                "candidate_chunk_ids": allowed,
                "ordered_chunk_ids": ranking.ordered_chunk_ids,
                "rationale": ranking.rationale,
                "raw_content": result.content,
                "request_hash": result.request_hash,
                "cache_hit": result.cache_hit,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "cost_usd": sum(float(item["cost_usd"]) for item in attempts),
                "model_id": result.model_id,
                "attempts": attempts,
            }
        )
    return cases


@guarded_capture(LESSON_ID)
def main() -> None:
    args = demo_parser(LESSON_ID, accepts_provider=True).parse_args()
    if args.provider not in (None, "openai"):
        raise ValueError("rag-3-3 usa OpenAI únicamente para el reranking listwise.")
    started = time.perf_counter()
    sanity = _load_sanity_check()
    embeddings = load_embedding_map()
    questions = load_golden_rows()
    answerable = [row for row in questions if row["expected_status"] == "answered"]
    wait_for_memory()
    encoder = TextCrossEncoder(
        model_name=MODEL_ID,
        cache_dir=str(CACHE_ROOT / "fastembed"),
        threads=2,
        providers=["CPUExecutionProvider"],
    )
    vocabulary_probe = _vocabulary_probe(encoder, sanity)

    with database() as uri, psycopg.connect(raw_psycopg_uri(uri)) as connection:
        hybrid_by_id = {
            str(row["query_id"]): hybrid_postgres_rank(
                connection,
                row,
                embeddings[str(row["query_id"])],
                limit=QUALITY_SHORTLIST_K,
            )["rrf"]
            for row in questions
        }
        shown = answerable[0]
        shown_id = str(shown["query_id"])
        cross_by_id = {
            str(row["query_id"]): _rerank(
                encoder,
                str(row["question"]),
                hybrid_by_id[str(row["query_id"])],
            )
            for row in questions
        }
        cross_report = evaluate_rows(
            questions,
            lambda row: _rerank(
                encoder,
                str(row["question"]),
                hybrid_postgres_rank(
                    connection,
                    row,
                    embeddings[str(row["query_id"])],
                    limit=QUALITY_SHORTLIST_K,
                )["rrf"],
            ),
        )
        listwise_cases = _listwise_cases(
            answerable,
            {str(row["query_id"]): hybrid_by_id[str(row["query_id"])] for row in answerable},
            offline=args.offline,
            capture_dir=args.capture_dir,
        )
        listwise_order = {
            str(case["query_id"]): list(case["ordered_chunk_ids"]) for case in listwise_cases
        }
        listwise_by_id = {
            query_id: _ordered_hits(hybrid_by_id[query_id], order)
            if order
            else hybrid_by_id[query_id]
            for query_id, order in listwise_order.items()
        }
        listwise_report = evaluate_rows(
            questions,
            lambda row: listwise_by_id.get(
                str(row["query_id"]), hybrid_by_id[str(row["query_id"])]
            ),
        )
        db = {**server_info(), **database_inventory(connection)}

    footprint = _load_hardware_footprint()
    cross_aggregate = cross_report["aggregates"]
    listwise_aggregate = listwise_report["aggregates"]
    listwise_cost = sum(float(case.get("cost_usd", 0.0)) for case in listwise_cases)
    lines = [
        f"{MODEL_ID} · cross-encoder reranker (CPU)",
        (
            "sanity_v3=query vs page_content passage text; "
            f"gold_separated={sanity['separated_count']}/{sanity['pair_count']}"
        ),
        *[
            (
                f"  {case['query_id']} gold_raw={case['gold_raw_score']:.6f} "
                f"unrelated_raw={case['unrelated_raw_score']:.6f} "
                f"margin={case['margin']:+.6f}"
            )
            for case in sanity["cases"]
        ],
        *_format_vocabulary_probe(vocabulary_probe),
        (
            f"quality_shortlist={QUALITY_SHORTLIST_K} "
            "backend=PostgreSQL pgvector + FTS + RRF; mismo pool para ambos rerankers"
        ),
        (
            "hardware_benchmark=v3 premeasured; shortlist contract=12 candidates; "
            f"warm_p95_ms={footprint['warm_p95_ms']} "
            f"incremental_peak_rss_mb={footprint['incremental_peak_rss_mb']}"
        ),
        f"db={db['server_version']} pgvector={db['pgvector_extversion']}",
        f"query_id={shown_id} pregunta={shown['question']}",
        *print_ranking("before: hybrid PostgreSQL", hybrid_by_id[shown_id]),
        *print_ranking("after: cross-encoder", cross_by_id[shown_id]),
        (
            "chunk_MRR@10 "
            f"cross_encoder={cross_aggregate['mrr_at_10']:.6f} "
            f"listwise={listwise_aggregate['mrr_at_10']:.6f} "
            f"delta={listwise_aggregate['mrr_at_10'] - cross_aggregate['mrr_at_10']:+.6f} "
            f"n={len(answerable)}"
        ),
        (
            "document_secondary_MRR@10 "
            f"cross_encoder={cross_aggregate['document_mrr_at_10']:.6f} "
            f"listwise={listwise_aggregate['document_mrr_at_10']:.6f} "
            f"n={cross_aggregate['document_mrr_at_10_n']}"
        ),
        f"listwise_ledger_cost_usd={listwise_cost:.10f}",
    ]
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "benchmark_reused": True,
            "sanity_pairs_n": sanity["pair_count"],
            "sanity_separated_n": sanity["separated_count"],
            "vocabulary_probe_phrasings_n": len(vocabulary_probe["phrasings"]),
            "benchmark_candidate_count": BENCHMARK_SHORTLIST_K,
            "warm_p95_ms": footprint["warm_p95_ms"],
            "incremental_peak_rss_mb": footprint["incremental_peak_rss_mb"],
            "cross_encoder_mrr_at_10": cross_aggregate["mrr_at_10"],
            "cross_encoder_mrr_at_10_n": cross_aggregate["mrr_at_10_n"],
            "listwise_mrr_at_10": listwise_aggregate["mrr_at_10"],
            "listwise_mrr_at_10_n": listwise_aggregate["mrr_at_10_n"],
            "cross_encoder_document_mrr_at_10": cross_aggregate["document_mrr_at_10"],
            "listwise_document_mrr_at_10": listwise_aggregate["document_mrr_at_10"],
            "listwise_minus_cross_mrr": (
                listwise_aggregate["mrr_at_10"] - cross_aggregate["mrr_at_10"]
            ),
            "answerable_n": len(answerable),
            "listwise_cost_usd": round(listwise_cost, 10),
        },
        artifacts={
            "rankings.json": {
                "query": shown,
                "hybrid": [hit_json(hit) for hit in hybrid_by_id[shown_id]],
                "cross_encoder": [hit_json(hit) for hit in cross_by_id[shown_id]],
                "listwise": [hit_json(hit) for hit in listwise_by_id[shown_id]],
            },
            "memory.json": footprint,
            "cross-encoder-sanity-v3.json": SANITY_PATH,
            "vocabulary-probe.json": vocabulary_probe,
            "listwise.json": {"cases": listwise_cases},
            "eval.json": cross_report,
            "listwise-eval.json": listwise_report,
            "database.json": db,
        },
        provider="openai",
        model_id=str(listwise_cases[0].get("model_id", OPENAI_CHAT_MODEL)),
        run_extra={
            "database": db,
            "reranker_model_id": MODEL_ID,
            "retrieval_backend": "postgresql-pgvector-fts-rrf",
            "authorization": "sql-prefilter-tenant-and-role",
            "quality_shortlist_k": QUALITY_SHORTLIST_K,
            "listwise_input": "query-vs-page_content-passage",
            "listwise_passage_char_limit": LISTWISE_PASSAGE_CHARS,
            "hardware_measurement_reused": True,
            "cross_encoder_input": "query-vs-page_content-passage",
            "sanity_check": "three-predeclared-gold-vs-unrelated-pairs",
        },
        command_args=("--provider", args.provider) if args.provider else (),
    )


if __name__ == "__main__":
    main()
