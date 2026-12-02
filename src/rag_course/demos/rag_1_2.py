"""Lección 1.2 · baseline demo-rag compartido, denso y sin filtros."""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from rag_course.capture import write_capture_package
from rag_course.cli import demo_parser
from rag_course.config import DATA_ROOT, OPENAI_EMBEDDING_MODEL, PROJECT_ROOT
from rag_course.demos._group1 import (
    frozen_demo_command,
    load_json,
    report_aggregates,
    report_rows,
    validate_baseline,
    validate_frozen_hashes,
)
from rag_course.heavy import guarded_heavy

LESSON_ID = "rag-1-2"
BASELINE = PROJECT_ROOT / "artifacts" / "evals" / "demo-rag.json"
GOLDEN = DATA_ROOT / "eval" / "golden.jsonl"
CORPUS_MANIFEST = DATA_ROOT / "corpus-manifest.json"


_N_FALLBACKS = {
    "chunk_recall_at_5": ("answerable_n", "n_answerable"),
    "chunk_mrr_at_10": ("answerable_n", "n_answerable"),
    "document_recall_at_5": ("answerable_n", "n_answerable"),
    "document_mrr_at_10": ("answerable_n", "n_answerable"),
    "span_coverage_at_5": ("synthesis_n", "n_synthesis"),
    "unauthorized_hit_rate_at_5": ("acl_n", "n_acl"),
    "tenant_leak_rate_at_5": ("tenant_n", "n_tenant"),
    "abstention_accuracy": ("unanswerable_n", "n_unanswerable"),
    "p50_latency_ms": ("question_count",),
    "p95_latency_ms": ("question_count",),
}


def _metric(aggregate: Mapping[str, Any], name: str, *fallbacks: str) -> tuple[float, int]:
    names = (name, *fallbacks)
    for candidate in names:
        value = aggregate.get(candidate)
        if value is None:
            continue
        if isinstance(value, Mapping):
            count = value.get("n")
            if count is None:
                raise ValueError(f"La métrica {candidate} no declara n.")
            return float(value.get("value", 0.0)), int(count)
        count = aggregate.get(f"{candidate}_n")
        if count is None:
            for count_name in _N_FALLBACKS.get(name, ()):
                if aggregate.get(count_name) is not None:
                    count = aggregate[count_name]
                    break
        if count is None:
            raise ValueError(f"La métrica {candidate} no declara n.")
        return float(value), int(count)
    raise ValueError(f"El baseline no contiene la métrica {name}.")


def _row_value(row: Mapping[str, Any], name: str, legacy: str) -> float | None:
    value = row.get(name, row.get(legacy, 0.0))
    if value is None:
        return None
    if isinstance(value, Mapping):
        value = value.get("value", 0.0)
    return float(value)


def _display_metric(value: float | None) -> str:
    return "—" if value is None else f"{value:.3f}"


def render(report: dict[str, Any]) -> str:
    rows = report_rows(report)
    aggregate = report_aggregates(report)
    chunk_recall = _metric(aggregate, "chunk_recall_at_5", "recall_at_5")
    chunk_mrr = _metric(aggregate, "chunk_mrr_at_10", "mrr_at_10")
    document_recall = _metric(aggregate, "document_recall_at_5")
    document_mrr = _metric(aggregate, "document_mrr_at_10")
    span_coverage = _metric(aggregate, "span_coverage_at_5")
    unauthorized = _metric(aggregate, "unauthorized_hit_rate_at_5")
    tenant_leak = _metric(aggregate, "tenant_leak_rate_at_5")
    abstention = _metric(aggregate, "abstention_accuracy")
    p50 = _metric(aggregate, "p50_latency_ms")
    p95 = _metric(aggregate, "p95_latency_ms")
    lines = [
        f"RAG 1.2 | demo-rag sin filtros | {report.get('backend', 'backend-no-declarado')}",
        f"embedding cacheado: {OPENAI_EMBEDDING_MODEL}",
        "query  categoría                 chunk R@5  chunk MRR  estado",
    ]
    for row in rows:
        chunk_recall_row = _row_value(row, "chunk_recall_at_5", "recall_at_5")
        chunk_mrr_row = _row_value(row, "chunk_mrr_at_10", "mrr_at_10")
        lines.append(
            f"{str(row['query_id']):<6} {str(row.get('category', '—'))[:24]:<25} "
            f"{_display_metric(chunk_recall_row):<10} "
            f"{_display_metric(chunk_mrr_row):<10} "
            f"{row.get('observed_status', '—')}"
        )
    lines.extend(
        [
            "",
            f"chunk recall@5: {chunk_recall[0]:.3f} (n={chunk_recall[1]})",
            f"chunk MRR@10: {chunk_mrr[0]:.3f} (n={chunk_mrr[1]})",
            f"document recall@5: {document_recall[0]:.3f} (n={document_recall[1]})",
            f"document MRR@10: {document_mrr[0]:.3f} (n={document_mrr[1]})",
            f"span coverage@5: {span_coverage[0]:.3f} (n={span_coverage[1]})",
            f"unauthorized_hit_rate@5: {unauthorized[0]:.3f} (n={unauthorized[1]})",
            f"tenant_leak_rate@5: {tenant_leak[0]:.3f} (n={tenant_leak[1]})",
            f"abstention_accuracy: {abstention[0]:.3f} (n={abstention[1]})",
            f"p50 retrieval: {p50[0]:.5f} ms (n={p50[1]})",
            f"p95 retrieval: {p95[0]:.5f} ms (n={p95[1]})",
            "nuevas llamadas OpenAI: 0 (artefacto y embeddings cacheados)",
        ]
    )
    return "\n".join(lines) + "\n"


@guarded_heavy(LESSON_ID)
def main() -> None:
    parser = demo_parser(LESSON_ID)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--golden", type=Path, default=GOLDEN)
    args = parser.parse_args()
    started = time.perf_counter()
    report = load_json(args.baseline)
    validate_baseline(report)
    validate_frozen_hashes(report, corpus_manifest=CORPUS_MANIFEST, golden=args.golden)
    aggregate = report_aggregates(report)
    chunk_recall = _metric(aggregate, "chunk_recall_at_5", "recall_at_5")
    chunk_mrr = _metric(aggregate, "chunk_mrr_at_10", "mrr_at_10")
    unauthorized = _metric(aggregate, "unauthorized_hit_rate_at_5")
    tenant_leak = _metric(aggregate, "tenant_leak_rate_at_5")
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
            "answerable_n": chunk_recall[1],
            "chunk_recall_at_5": chunk_recall[0],
            "chunk_mrr_at_10": chunk_mrr[0],
            "unauthorized_hit_rate_at_5": unauthorized[0],
            "tenant_leak_rate_at_5": tenant_leak[0],
        },
        artifacts={
            "demo-rag.json": json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        },
        capture_dir=args.capture_dir,
        run_extra={
            "source_baseline": args.baseline.relative_to(PROJECT_ROOT).as_posix(),
            "cache_hit": True,
            "new_openai_calls": 0,
            "observed_cost_usd": 0.0,
            "backend": report.get("backend"),
            "database": report.get("database"),
            "metrics": aggregate,
            "shared_index": True,
            "acl_filter": False,
            "tenant_filter": False,
            "abstention": False,
        },
    )
    print(stdout, end="")


if __name__ == "__main__":
    main()
