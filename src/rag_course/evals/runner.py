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
    span_coverage_at_k,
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


def _is_acl_question(question: GoldenQuestion) -> bool:
    return "acl" in question.category.casefold() or (
        question.expected_status == "not_authorized"
        and "tenant" not in question.category.casefold()
    )


def _is_tenant_question(question: GoldenQuestion) -> bool:
    return "tenant" in question.category.casefold()


def _mean(values: Sequence[float]) -> float:
    return statistics.fmean(values) if values else 0.0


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
        chunk_ids = [hit.chunk_id for hit in result.hits]
        document_ids = [hit.document_id for hit in result.hits]
        must_not = set(question.must_not_retrieve)
        forbidden_ranked = [
            chunk_id if chunk_id in must_not else document_id
            for chunk_id, document_id in zip(chunk_ids, document_ids, strict=True)
        ]
        answerable = question.expected_status == "answered"
        chunk_recall = (
            recall_at_k(set(question.gold_chunk_ids), chunk_ids, 5) if answerable else None
        )
        chunk_mrr = mrr_at_k(set(question.gold_chunk_ids), chunk_ids, 10) if answerable else None
        document_recall = (
            recall_at_k(set(question.gold_document_ids), document_ids, 5) if answerable else None
        )
        document_mrr = (
            mrr_at_k(set(question.gold_document_ids), document_ids, 10) if answerable else None
        )
        span_coverage = (
            span_coverage_at_k(set(question.required_chunk_ids), chunk_ids, 5)
            if question.required_chunk_ids
            else None
        )
        is_acl = _is_acl_question(question)
        is_tenant = _is_tenant_question(question)
        row = {
            "query_id": question.query_id,
            "category": question.category,
            "expected_status": question.expected_status,
            "observed_status": result.status,
            "answerable": answerable,
            "retrieved_chunk_ids": chunk_ids,
            "retrieved_document_ids": document_ids,
            "chunk_recall_at_5": chunk_recall,
            "chunk_mrr_at_10": chunk_mrr,
            "document_recall_at_5": document_recall,
            "document_mrr_at_10": document_mrr,
            "span_coverage_at_5": span_coverage,
            # Alias primario conservado para consumidores de v1.
            "recall_at_5": chunk_recall,
            "mrr_at_10": chunk_mrr,
            "unauthorized_hit_rate_at_5": (
                unauthorized_hit_rate_at_k(must_not, forbidden_ranked, 5) if is_acl else None
            ),
            "tenant_leak_rate_at_5": (
                tenant_leak_rate_at_k(question.tenant_id, [hit.tenant_id for hit in result.hits], 5)
                if is_tenant
                else None
            ),
            "latency_ms": result.latency_ms,
        }
        rows.append(row)
        expected_statuses.append(question.expected_status)
        observed_statuses.append(result.status)
    answerable_rows = [row for row in rows if row["answerable"]]
    synthesis_rows = [row for row in answerable_rows if row["span_coverage_at_5"] is not None]
    acl_rows = [row for row in rows if row["unauthorized_hit_rate_at_5"] is not None]
    tenant_rows = [row for row in rows if row["tenant_leak_rate_at_5"] is not None]
    unanswerable_rows = [row for row in rows if not row["answerable"]]
    latencies = [row["latency_ms"] for row in rows]

    chunk_recall = _mean([row["chunk_recall_at_5"] for row in answerable_rows])
    chunk_mrr = _mean([row["chunk_mrr_at_10"] for row in answerable_rows])
    document_recall = _mean([row["document_recall_at_5"] for row in answerable_rows])
    document_mrr = _mean([row["document_mrr_at_10"] for row in answerable_rows])
    span_coverage = _mean([row["span_coverage_at_5"] for row in synthesis_rows])
    unauthorized_rate = _mean([row["unauthorized_hit_rate_at_5"] for row in acl_rows])
    tenant_rate = _mean([row["tenant_leak_rate_at_5"] for row in tenant_rows])
    abstention = abstention_accuracy(expected_statuses, observed_statuses)
    aggregate = {
        "question_count": len(rows),
        "relevance": {
            "chunk": {
                "recall_at_5": chunk_recall,
                "mrr_at_10": chunk_mrr,
                "n": len(answerable_rows),
            },
            "document": {
                "recall_at_5": document_recall,
                "mrr_at_10": document_mrr,
                "n": len(answerable_rows),
            },
            "synthesis": {
                "span_coverage_at_5": span_coverage,
                "n": len(synthesis_rows),
            },
        },
        "security": {
            "unauthorized_hit_rate_at_5": {
                "value": unauthorized_rate,
                "n": len(acl_rows),
                "hard_gate": 0.0,
            },
            "tenant_leak_rate_at_5": {
                "value": tenant_rate,
                "n": len(tenant_rows),
                "hard_gate": 0.0,
            },
        },
        "abstention": {"accuracy": abstention, "n": len(unanswerable_rows)},
        "latency": {
            "p50_ms": statistics.median(latencies) if latencies else 0.0,
            "p95_ms": _percentile(latencies, 0.95),
            "n": len(latencies),
        },
        # Alias planos para los demos; todos llevan un denominador explícito.
        "recall_at_5": chunk_recall,
        "recall_at_5_n": len(answerable_rows),
        "mrr_at_10": chunk_mrr,
        "mrr_at_10_n": len(answerable_rows),
        "document_recall_at_5": document_recall,
        "document_recall_at_5_n": len(answerable_rows),
        "document_mrr_at_10": document_mrr,
        "document_mrr_at_10_n": len(answerable_rows),
        "span_coverage_at_5": span_coverage,
        "span_coverage_at_5_n": len(synthesis_rows),
        "unauthorized_hit_rate_at_5": unauthorized_rate,
        "unauthorized_hit_rate_at_5_n": len(acl_rows),
        "tenant_leak_rate_at_5": tenant_rate,
        "tenant_leak_rate_at_5_n": len(tenant_rows),
        "abstention_accuracy": abstention,
        "abstention_accuracy_n": len(unanswerable_rows),
        "p50_latency_ms": statistics.median(latencies) if latencies else 0.0,
        "p95_latency_ms": _percentile(latencies, 0.95),
        "latency_n": len(latencies),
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
