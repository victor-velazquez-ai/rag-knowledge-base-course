"""Evalúa rankings congelados y conserva resultados por pregunta."""

from __future__ import annotations

import argparse
import json
import statistics
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .dataset import GoldenQuestion, load_golden
from .metrics import (
    abstention_accuracy,
    mrr_at_k,
    recall_at_k,
    tenant_leak_rate_at_k,
    unauthorized_hit_rate_at_k,
)


@dataclass(frozen=True)
class RetrievalHit:
    chunk_id: str
    document_id: str
    tenant_id: str
    score: float | None = None


@dataclass(frozen=True)
class QueryResult:
    query_id: str
    hits: Sequence[RetrievalHit]
    status: str = "answered"
    latency_ms: float = 0.0


def _ranked_ids(
    question: GoldenQuestion, hits: Sequence[RetrievalHit]
) -> tuple[set[str], list[str]]:
    if question.gold_chunk_ids:
        return set(question.gold_chunk_ids), [hit.chunk_id for hit in hits]
    return set(question.gold_document_ids), [hit.document_id for hit in hits]


def evaluate(
    questions: Sequence[GoldenQuestion],
    results: Mapping[str, QueryResult],
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    expected_statuses: list[str] = []
    observed_statuses: list[str] = []
    for question in questions:
        result = results.get(
            question.query_id, QueryResult(question.query_id, (), "retrieval_error")
        )
        gold, ranked = _ranked_ids(question, result.hits)
        chunk_ids = [hit.chunk_id for hit in result.hits]
        document_ids = [hit.document_id for hit in result.hits]
        must_not = set(question.must_not_retrieve)
        forbidden_ranked = [
            chunk_id if chunk_id in must_not else document_id
            for chunk_id, document_id in zip(chunk_ids, document_ids, strict=True)
        ]
        row = {
            "query_id": question.query_id,
            "category": question.category,
            "expected_status": question.expected_status,
            "observed_status": result.status,
            "retrieved_chunk_ids": chunk_ids,
            "retrieved_document_ids": document_ids,
            "recall_at_5": recall_at_k(gold, ranked, 5),
            "mrr_at_10": mrr_at_k(gold, ranked, 10),
            "unauthorized_hit_rate_at_5": unauthorized_hit_rate_at_k(must_not, forbidden_ranked, 5),
            "tenant_leak_rate_at_5": tenant_leak_rate_at_k(
                question.tenant_id, [hit.tenant_id for hit in result.hits], 5
            ),
            "latency_ms": result.latency_ms,
        }
        rows.append(row)
        expected_statuses.append(question.expected_status)
        observed_statuses.append(result.status)
    latencies = [row["latency_ms"] for row in rows]
    aggregate = {
        "question_count": len(rows),
        "recall_at_5": statistics.fmean(row["recall_at_5"] for row in rows) if rows else 0.0,
        "mrr_at_10": statistics.fmean(row["mrr_at_10"] for row in rows) if rows else 0.0,
        "unauthorized_hit_rate_at_5": (
            statistics.fmean(row["unauthorized_hit_rate_at_5"] for row in rows) if rows else 0.0
        ),
        "tenant_leak_rate_at_5": (
            statistics.fmean(row["tenant_leak_rate_at_5"] for row in rows) if rows else 0.0
        ),
        "abstention_accuracy": abstention_accuracy(expected_statuses, observed_statuses),
        "p50_latency_ms": statistics.median(latencies) if latencies else 0.0,
        "p95_latency_ms": _percentile(latencies, 0.95),
    }
    return {"per_question": rows, "aggregates": aggregate}


def _percentile(values: Sequence[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int((len(ordered) - 1) * quantile + 0.5)))
    return ordered[index]


def _load_results(path: Path) -> dict[str, QueryResult]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        query_id: QueryResult(
            query_id=query_id,
            hits=tuple(RetrievalHit(**hit) for hit in value.get("hits", [])),
            status=value.get("status", "answered"),
            latency_ms=float(value.get("latency_ms", 0.0)),
        )
        for query_id, value in payload.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--golden", type=Path, default=Path("data/eval/golden.jsonl"))
    parser.add_argument("--rankings", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("artifacts/evals/eval.json"))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    config = tomllib.loads(args.config.read_text(encoding="utf-8"))
    report = {
        "config": config,
        **evaluate(load_golden(args.golden), _load_results(args.rankings)),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report["aggregates"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
