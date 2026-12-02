"""rag-3-3: benchmark real del cross-encoder y comparación listwise OpenAI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import psutil
from fastembed.rerank.cross_encoder import TextCrossEncoder

from rag_course.budget import OpenAILedger, budgeted_openai_chat, file_lock
from rag_course.cli import demo_parser
from rag_course.config import CACHE_ROOT, OPENAI_CHAT_MODEL
from rag_course.db import wait_for_memory
from rag_course.evals.metrics import mrr_at_k
from rag_course.manifests import write_json
from rag_course.retrieval.models import RetrievalCandidate
from rag_course.retrieval.rerank import (
    benchmark_cross_encoder,
    cross_encoder_rerank,
    listwise_messages,
    parse_listwise,
)

from ._group2_runtime import capture, evaluate_rows, hit_json, print_ranking
from ._group2_support import (
    RankedHit,
    dense_rank,
    latency_summary,
    load_chunks,
    load_embedding_map,
    load_golden_rows,
)

LESSON_ID = "rag-3-3"
MODEL_ID = "Xenova/ms-marco-MiniLM-L-6-v2"
BENCHMARK_CACHE_DIR = CACHE_ROOT / "fastembed-rag-3-3-benchmark"
BENCHMARK_SERIES = "g2-final-v1"
REJECTED_REQUEST_HASH = "40b6f623846ccf53ea051816d2e480bee363eab3bd539a13afd37c9530ce7016"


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


def _assert_no_conflicting_heavy_process() -> None:
    current = {os.getpid(), os.getppid()}
    conflicts = []
    needles = ("parse_corpus", "rag_2_1", "docling", "benchmark-worker")
    for process in psutil.process_iter(["pid", "cmdline"]):
        if process.pid in current:
            continue
        command = " ".join(process.info.get("cmdline") or ()).casefold()
        if any(needle in command for needle in needles):
            conflicts.append({"pid": process.pid, "command": command[:160]})
    if conflicts:
        raise RuntimeError(f"Hay otro parse/benchmark activo: {conflicts}")


def _benchmark_worker(input_path: Path, output_path: Path) -> None:
    payload = json.loads(input_path.read_text(encoding="utf-8"))
    candidates = [RetrievalCandidate(**item) for item in payload["candidates"]]
    result = benchmark_cross_encoder(
        str(payload["query"]),
        candidates,
        cache_dir=BENCHMARK_CACHE_DIR,
        warm_repetitions=30,
    )
    write_json(output_path, result.as_dict())


def benchmark_fresh(query: str, hits: list[RankedHit]) -> tuple[list[RankedHit], dict[str, Any]]:
    """Aísla el benchmark en un intérprete nuevo y devuelve solo evidencia JSON."""
    if len(hits) != 12:
        raise ValueError("El benchmark necesita 12 candidatos reales.")
    wait_for_memory()
    _assert_no_conflicting_heavy_process()
    worker_root = CACHE_ROOT / "benchmark-rag-3-3"
    worker_root.mkdir(parents=True, exist_ok=True)
    input_path = worker_root / "input.json"
    output_path = worker_root / "output-final-v1.json"
    write_json(
        input_path,
        {"query": query, "candidates": [asdict(_as_candidate(hit)) for hit in hits]},
    )
    command = [
        sys.executable,
        "-m",
        "rag_course.demos.rag_3_3",
        "--benchmark-worker",
        str(input_path),
        "--benchmark-output",
        str(output_path),
    ]
    with file_lock(CACHE_ROOT / "heavy-step.lock", timeout_seconds=300):
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"Falló el worker del benchmark: {completed.stderr}")
    memory = json.loads(output_path.read_text(encoding="utf-8"))
    by_id = {hit.chunk_id: hit for hit in hits}
    ranked = [
        replace(by_id[chunk_id], rerank_score=float(score))
        for chunk_id, score in zip(memory["ranked_chunk_ids"], memory["ranked_scores"], strict=True)
    ]
    return ranked, {
        "memory": memory,
        "worker_stdout": completed.stdout,
        "worker_stderr": completed.stderr,
    }


def _ranking_from_memory(hits: list[RankedHit], memory: dict[str, Any]) -> list[RankedHit]:
    if memory.get("model_id") != MODEL_ID or memory.get("candidate_count") != 12:
        raise ValueError("La evidencia cacheada no corresponde al benchmark editorial.")
    by_id = {hit.chunk_id: hit for hit in hits}
    if set(memory["ranked_chunk_ids"]) != set(by_id):
        raise ValueError("La evidencia cacheada no corresponde al candidate pool actual.")
    return [
        replace(by_id[chunk_id], rerank_score=float(score))
        for chunk_id, score in zip(memory["ranked_chunk_ids"], memory["ranked_scores"], strict=True)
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


def _mrr_for_order(row: dict[str, Any], order: list[str], hits: list[RankedHit]) -> float:
    if row.get("gold_chunk_ids"):
        return mrr_at_k(set(row["gold_chunk_ids"]), order, 10)
    document_by_chunk = {hit.chunk_id: hit.document_id for hit in hits}
    documents = [document_by_chunk[chunk_id] for chunk_id in order]
    return mrr_at_k(set(row["gold_document_ids"]), documents, 10)


def listwise_trials(
    row: dict[str, Any], hits: list[RankedHit], *, offline: bool
) -> list[dict[str, Any]]:
    cached_path = Path("artifacts/captures/rag-3-3/listwise.json")
    rejected_path = Path(f"artifacts/request-cache/chat/{REJECTED_REQUEST_HASH}.json")
    if offline or (cached_path.exists() and rejected_path.exists()):
        if not cached_path.exists():
            raise FileNotFoundError("La captura listwise no existe; ejecútala una vez con OpenAI.")
        trials = json.loads(cached_path.read_text(encoding="utf-8"))["trials"]
        return [{**trial, "replayed_from_valid_capture": True} for trial in trials]
    query = str(row["question"])
    candidates = [_as_candidate(hit) for hit in hits[:10]]
    allowed = [candidate.chunk_id for candidate in candidates]
    before_mrr = _mrr_for_order(row, allowed, hits)
    trials: list[dict[str, Any]] = []
    for trial in range(1, 4):
        messages = listwise_messages(query, candidates)
        user_payload = json.loads(messages[-1]["content"])
        user_payload["trial"] = trial
        user_payload["benchmark_series"] = BENCHMARK_SERIES
        messages[-1] = {**messages[-1], "content": json.dumps(user_payload, ensure_ascii=False)}
        tick = time.perf_counter()
        result = budgeted_openai_chat(
            messages,
            lesson_id=LESSON_ID,
            max_output_tokens=768,
            lesson_cap_usd=0.03,
        )
        ranking = parse_listwise(result.content, allowed)
        trials.append(
            {
                "trial": trial,
                "order": ranking.ordered_chunk_ids,
                "rationale": ranking.rationale,
                "raw_content": result.content,
                "latency_ms": round((time.perf_counter() - tick) * 1000, 3),
                "request_hash": result.request_hash,
                "cache_hit": result.cache_hit,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "cost_usd": result.cost_usd,
                "model_id": result.model_id,
                "mrr_at_10": _mrr_for_order(row, ranking.ordered_chunk_ids, hits),
                "mrr_delta": _mrr_for_order(row, ranking.ordered_chunk_ids, hits) - before_mrr,
            }
        )
    return trials


def main() -> None:
    parser = demo_parser(LESSON_ID, accepts_provider=True)
    parser.add_argument("--benchmark-worker", type=Path)
    parser.add_argument("--benchmark-output", type=Path)
    args = parser.parse_args()
    if args.benchmark_worker:
        if args.benchmark_output is None:
            parser.error("--benchmark-output es obligatorio para el worker")
        _benchmark_worker(args.benchmark_worker, args.benchmark_output)
        return
    if args.provider not in (None, "openai"):
        raise ValueError("rag-3-3 usa OpenAI únicamente para la variante listwise.")
    started = time.perf_counter()
    chunks = load_chunks()
    embeddings = load_embedding_map()
    questions = load_golden_rows()
    row = next(item for item in questions if item["expected_status"] == "answered")
    candidates = dense_rank(
        embeddings[str(row["query_id"])],
        chunks,
        embeddings,
        tenant_id=str(row["tenant_id"]),
        role=str(row["role"]),
        limit=12,
    )
    if args.offline:
        memory = json.loads(
            Path("artifacts/captures/rag-3-3/memory.json").read_text(encoding="utf-8")
        )
        cross_ranking = _ranking_from_memory(candidates, memory)
        measured = {"memory": memory, "worker_stdout": "", "worker_stderr": ""}
        benchmark_replayed = True
    else:
        worker_output = CACHE_ROOT / "benchmark-rag-3-3" / "output-final-v1.json"
        if worker_output.exists():
            memory = json.loads(worker_output.read_text(encoding="utf-8"))
            cross_ranking = _ranking_from_memory(candidates, memory)
            measured = {"memory": memory, "worker_stdout": "", "worker_stderr": ""}
            benchmark_replayed = True
        else:
            cross_ranking, measured = benchmark_fresh(str(row["question"]), candidates)
            benchmark_replayed = False
    trials = listwise_trials(row, candidates[:10], offline=args.offline)

    encoder = TextCrossEncoder(
        model_name=MODEL_ID,
        cache_dir=str(CACHE_ROOT / "fastembed"),
        threads=2,
        providers=["CPUExecutionProvider"],
    )

    cross_report = evaluate_rows(
        questions,
        lambda question: _rerank(
            encoder,
            str(question["question"]),
            dense_rank(
                embeddings[str(question["query_id"])],
                chunks,
                embeddings,
                tenant_id=str(question["tenant_id"]),
                role=str(question["role"]),
                limit=12,
            ),
        ),
    )
    memory = measured["memory"]
    memory["cache_dir"] = ".cache/fastembed-rag-3-3-benchmark"
    ledger = OpenAILedger().snapshot()
    calls_by_hash = {str(call.get("request_hash")): call for call in ledger["calls"]}
    for trial in trials:
        call = calls_by_hash.get(str(trial["request_hash"]), {})
        trial["ledger_latency_ms"] = round(
            1000 * (float(call.get("completed_unix", 0.0)) - float(call.get("created_unix", 0.0))),
            3,
        )
    listwise_latency = latency_summary([trial["ledger_latency_ms"] for trial in trials])
    listwise_mrr = latency_summary([trial["mrr_at_10"] for trial in trials])
    listwise_cost = sum(
        float(call.get("cost_usd", 0.0))
        for call in ledger["calls"]
        if call.get("lesson_id") == LESSON_ID
    )
    lines = [
        f"{MODEL_ID} · cross-encoder reranker (CPU)",
        f"query_id={row['query_id']} candidate_pool={len(candidates)} backend=numpy-exact-cache",
        *print_ranking("before: dense exact cache", candidates),
        *print_ranking("after: cross-encoder", cross_ranking),
        "memory=" + json.dumps(memory, ensure_ascii=False, sort_keys=True),
        "listwise="
        + json.dumps(
            [
                {key: value for key, value in trial.items() if key != "raw_content"}
                for trial in trials
            ],
            ensure_ascii=False,
            sort_keys=True,
        ),
        "listwise_summary="
        + json.dumps(
            {
                "p50_latency_ms": listwise_latency["p50_ms"],
                "p95_latency_ms": listwise_latency["p95_ms"],
                "median_mrr_at_10": listwise_mrr["p50_ms"],
                "median_mrr_delta": listwise_mrr["p50_ms"]
                - _mrr_for_order(row, [hit.chunk_id for hit in candidates[:10]], candidates),
                "ledger_cost_usd": listwise_cost,
            },
            sort_keys=True,
        ),
        "eval=" + json.dumps(cross_report["aggregates"], ensure_ascii=False, sort_keys=True),
    ]
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "download_bytes": memory["download_bytes"],
            "cold_start_ms": memory["cold_start_ms"],
            "warm_p95_ms": memory["warm_p95_ms"],
            "incremental_peak_rss_mb": memory["incremental_peak_rss_mb"],
            "listwise_median_mrr_delta": round(
                listwise_mrr["p50_ms"]
                - _mrr_for_order(row, [hit.chunk_id for hit in candidates[:10]], candidates),
                6,
            ),
        },
        artifacts={
            "rankings.json": {
                "query": row,
                "before_dense_exact_cache": [hit_json(hit) for hit in candidates],
                "cross_encoder": [hit_json(hit) for hit in cross_ranking],
            },
            "memory.json": memory,
            "listwise.json": {"trials": trials},
            "eval.json": cross_report,
            "benchmark-worker-stdout.txt": measured["worker_stdout"],
            "benchmark-worker-stderr.txt": measured["worker_stderr"],
            "rejected-listwise-attempt.json": json.loads(
                Path(f"artifacts/request-cache/chat/{REJECTED_REQUEST_HASH}.json").read_text(
                    encoding="utf-8"
                )
            ),
        },
        provider="openai",
        model_id=OPENAI_CHAT_MODEL,
        run_extra={
            "reranker_model_id": MODEL_ID,
            "retrieval_backend": "numpy-exact-cache",
            "live_retry_count": 2,
            "first_attempt": "incomplete:max_output_tokens=256",
            "benchmark_replayed_from_failed_capture": benchmark_replayed,
            "second_retry": "rejected:shortlist_not_preserved",
            "listwise_replayed_from_three_valid_ledgered_calls": True,
        },
        command_args=("--provider", args.provider) if args.provider else (),
    )


if __name__ == "__main__":
    main()
