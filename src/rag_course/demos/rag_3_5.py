"""rag-3-5: matriz de ablation calculada desde cuatro reportes reales."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from rag_course.cli import demo_parser
from rag_course.config import DATA_ROOT
from rag_course.manifests import sha256_file

from ._group2_runtime import capture, load_json, report_path

LESSON_ID = "rag-3-5"


def _aggregate(path: Path) -> dict[str, Any]:
    report = load_json(path)
    return dict(report.get("aggregates") or report.get("aggregate") or {})


def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    inputs = [
        ("vector exact", Path("artifacts/evals/baseline-vector.json")),
        ("dense + FTS + RRF", report_path("rag-3-2")),
        ("dense exact cache + cross-encoder", report_path("rag-3-3")),
        ("dense exact cache + cross-encoder + multi-query", report_path("rag-3-4")),
    ]
    matrix: list[dict[str, Any]] = []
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
        matrix.append(
            {
                "variant": variant,
                "status": "measured",
                "recall_at_5": aggregate["recall_at_5"],
                "mrr_at_10": aggregate["mrr_at_10"],
                "p50_latency_ms": aggregate["p50_latency_ms"],
                "p95_latency_ms": aggregate["p95_latency_ms"],
                "unauthorized_hit_rate_at_5": aggregate["unauthorized_hit_rate_at_5"],
                "tenant_leak_rate_at_5": aggregate["tenant_leak_rate_at_5"],
                "source": path.relative_to(Path.cwd()).as_posix()
                if path.is_absolute()
                else path.as_posix(),
            }
        )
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
        "variant                         recall@5  MRR@10  p50 ms  p95 ms  unauthorized  tenant",
    ]
    pending = [row for row in matrix if row["status"] != "measured"]
    for row in matrix:
        if row["status"] != "measured":
            lines.append(f"{row['variant']:<31} PENDING: required report missing")
            continue
        lines.append(
            f"{row['variant']:<31} {row['recall_at_5']:<9.4f} {row['mrr_at_10']:<7.4f} "
            f"{row['p50_latency_ms']:<7.3f} {row['p95_latency_ms']:<7.3f} "
            f"{row['unauthorized_hit_rate_at_5']:<12.4f} {row['tenant_leak_rate_at_5']:.4f}"
        )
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
