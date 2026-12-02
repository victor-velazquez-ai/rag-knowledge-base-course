"""Lección 1.2 · baseline vectorial congelado, pregunta por pregunta."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from rag_course.capture import write_capture_package
from rag_course.cli import demo_parser
from rag_course.config import OPENAI_EMBEDDING_MODEL, PROJECT_ROOT
from rag_course.demos._group1 import (
    frozen_demo_command,
    load_json,
    report_aggregates,
    report_rows,
    validate_baseline,
)

LESSON_ID = "rag-1-2"
BASELINE = PROJECT_ROOT / "artifacts" / "evals" / "baseline-vector.json"


def _metric(aggregate: dict[str, Any], name: str, fallback: str | None = None) -> float:
    value = aggregate.get(name, aggregate.get(fallback or "", 0.0))
    return float(value)


def render(report: dict[str, Any]) -> str:
    rows = report_rows(report)
    aggregate = report_aggregates(report)
    lines = [
        f"RAG 1.2 | {report.get('backend', 'backend-no-declarado')} | {OPENAI_EMBEDDING_MODEL}",
        "query  categoría                 recall@5  mrr@10  estado",
    ]
    for row in rows:
        lines.append(
            f"{str(row['query_id']):<6} {str(row.get('category', '—'))[:24]:<25} "
            f"{float(row.get('recall_at_5', 0.0)):<9.3f} "
            f"{float(row.get('mrr_at_10', 0.0)):<7.3f} "
            f"{row.get('observed_status', '—')}"
        )
    lines.extend(
        [
            "",
            f"recall@5: {_metric(aggregate, 'recall_at_5'):.3f}",
            f"MRR@10: {_metric(aggregate, 'mrr_at_10'):.3f}",
            f"unauthorized_hit_rate@5: {_metric(aggregate, 'unauthorized_hit_rate_at_5'):.3f}",
            f"tenant_leak_rate@5: {_metric(aggregate, 'tenant_leak_rate_at_5'):.3f}",
            f"abstention_accuracy: {_metric(aggregate, 'abstention_accuracy'):.3f}",
            f"p50 retrieval: {_metric(aggregate, 'p50_latency_ms'):.5f} ms",
            f"p95 retrieval: {_metric(aggregate, 'p95_latency_ms'):.5f} ms",
            "nuevas llamadas OpenAI: 0 (artefacto y embeddings cacheados)",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = demo_parser(LESSON_ID)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    args = parser.parse_args()
    started = time.perf_counter()
    report = load_json(args.baseline)
    validate_baseline(report)
    aggregate = report_aggregates(report)
    stdout = render(report)
    write_capture_package(
        LESSON_ID,
        command=frozen_demo_command(LESSON_ID, args.capture_dir),
        stdout=stdout,
        stdout_ansi=f"\x1b[1;36m{stdout.splitlines()[0]}\x1b[0m\n"
        + "\n".join(stdout.splitlines()[1:])
        + "\n",
        provider="openai",
        model_id=OPENAI_EMBEDDING_MODEL,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "question_count": len(report_rows(report)),
            "recall_at_5": _metric(aggregate, "recall_at_5"),
            "mrr_at_10": _metric(aggregate, "mrr_at_10"),
            "unauthorized_hit_rate_at_5": _metric(aggregate, "unauthorized_hit_rate_at_5"),
            "tenant_leak_rate_at_5": _metric(aggregate, "tenant_leak_rate_at_5"),
            "abstention_accuracy": _metric(aggregate, "abstention_accuracy"),
            "p50_latency_ms": _metric(aggregate, "p50_latency_ms"),
            "p95_latency_ms": _metric(aggregate, "p95_latency_ms"),
        },
        artifacts={
            "baseline-vector.json": json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False)
            + "\n"
        },
        capture_dir=args.capture_dir,
        run_extra={
            "source_baseline": args.baseline.relative_to(PROJECT_ROOT).as_posix(),
            "cache_hit": True,
            "new_openai_calls": 0,
            "observed_cost_usd": 0.0,
            "backend": report.get("backend"),
            "database": report.get("database"),
        },
    )
    print(stdout, end="")


if __name__ == "__main__":
    main()
