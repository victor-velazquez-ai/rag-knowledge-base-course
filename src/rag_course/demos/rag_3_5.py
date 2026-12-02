"""rag-3-5: matriz de ablation calculada desde cuatro reportes reales."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from rag_course.cli import demo_parser
from rag_course.config import DATA_ROOT
from rag_course.manifests import sha256_file

from ._group2_runtime import capture, guarded_capture, load_json, report_path

LESSON_ID = "rag-3-5"


def _aggregate(path: Path) -> dict[str, Any]:
    report = load_json(path)
    return dict(report.get("aggregates") or report.get("aggregate") or {})


@guarded_capture(LESSON_ID)
def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    inputs = [
        ("vector (secured dense)", report_path("rag-3-1")),
        ("dense + FTS + RRF", report_path("rag-3-2")),
        ("+ cross-encoder", report_path("rag-3-3")),
        ("+ multi-query", report_path("rag-3-4")),
    ]
    matrix: list[dict[str, Any]] = []
    previous: dict[str, Any] | None = None
    for variant, path in inputs:
        if not path.exists():
            matrix.append(
                {
                    "variant": variant,
                    "status": "pending_missing_input",
                    "source": path.as_posix(),
                    "reason": "required measurement report is missing",
                }
            )
            continue
        aggregate = _aggregate(path)
        measured = {
            "variant": variant,
            "status": "measured",
            "recall_at_5": aggregate["recall_at_5"],
            "mrr_at_10": aggregate["mrr_at_10"],
            "relevance_n": aggregate["recall_at_5_n"],
            "p50_latency_ms": aggregate["p50_latency_ms"],
            "p95_latency_ms": aggregate["p95_latency_ms"],
            "unauthorized_hit_rate_at_5": aggregate["unauthorized_hit_rate_at_5"],
            "unauthorized_n": aggregate["unauthorized_hit_rate_at_5_n"],
            "tenant_leak_rate_at_5": aggregate["tenant_leak_rate_at_5"],
            "tenant_n": aggregate["tenant_leak_rate_at_5_n"],
            "source": path.relative_to(Path.cwd()).as_posix()
            if path.is_absolute()
            else path.as_posix(),
        }
        if previous is not None:
            measured["recall_delta"] = measured["recall_at_5"] - previous["recall_at_5"]
            measured["mrr_delta"] = measured["mrr_at_10"] - previous["mrr_at_10"]
            measured["improves_relevance"] = (
                measured["recall_delta"] >= 0
                and measured["mrr_delta"] >= 0
                and (measured["recall_delta"] > 0 or measured["mrr_delta"] > 0)
            )
        else:
            measured["recall_delta"] = None
            measured["mrr_delta"] = None
            measured["improves_relevance"] = None
        matrix.append(measured)
        previous = measured
    safe = [
        row
        for row in matrix
        if row["status"] == "measured"
        and row["unauthorized_hit_rate_at_5"] == 0
        and row["tenant_leak_rate_at_5"] == 0
    ]
    accepted = max(safe, key=lambda row: (row["mrr_at_10"], row["recall_at_5"]))
    lines = [
        "Ablation · mismo corpus, gold set y gates de seguridad",
        (
            "variant                         n   recall@5  MRR@10  delta_recall  delta_MRR  "
            "p50 ms  p95 ms  unauthorized(n)  tenant(n)"
        ),
    ]
    pending = [row for row in matrix if row["status"] != "measured"]
    for row in matrix:
        if row["status"] != "measured":
            lines.append(f"{row['variant']:<31} PENDING: required report missing")
            continue
        recall_delta = "base" if row["recall_delta"] is None else f"{row['recall_delta']:+.4f}"
        mrr_delta = "base" if row["mrr_delta"] is None else f"{row['mrr_delta']:+.4f}"
        lines.append(
            f"{row['variant']:<31} {row['relevance_n']:<3} {row['recall_at_5']:<9.4f} "
            f"{row['mrr_at_10']:<7.4f} {recall_delta:<8} {mrr_delta:<7} "
            f"{row['p50_latency_ms']:<7.3f} {row['p95_latency_ms']:<7.3f} "
            f"{row['unauthorized_hit_rate_at_5']:.4f}({row['unauthorized_n']})       "
            f"{row['tenant_leak_rate_at_5']:.4f}({row['tenant_n']})"
        )
        if row["improves_relevance"] is False:
            lines.append(f"  resultado={row['variant']} no mejoró ambas métricas de relevancia")
    lines.append(f"mejor variante medida en esta suite={accepted['variant']}")
    lines.append(f"matrix_complete={str(not pending).lower()}")
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "accepted_variant": accepted["variant"],
            "best_recall_at_5": accepted["recall_at_5"],
            "best_mrr_at_10": accepted["mrr_at_10"],
            "security_gates_passed": len(safe) == len(matrix) - len(pending),
            "matrix_complete": not pending,
        },
        artifacts={
            "ablation.json": {
                "corpus_hash": json.loads(
                    (DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8")
                )["corpus_hash"],
                "eval_sha256": sha256_file(DATA_ROOT / "eval" / "golden.jsonl"),
                "matrix": matrix,
                "accepted_variant": accepted["variant"],
                "complete": not pending,
            }
        },
        run_extra={
            "matrix_complete": not pending,
            "source_reports": [str(path) for _, path in inputs],
        },
    )


if __name__ == "__main__":
    main()
