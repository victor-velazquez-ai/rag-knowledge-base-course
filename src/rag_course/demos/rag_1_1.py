"""Lección 1.1 · seis fallos visibles antes de cambiar el pipeline."""

from __future__ import annotations

import time
from pathlib import Path

from rag_course.capture import write_capture_package
from rag_course.cli import demo_parser
from rag_course.config import DATA_ROOT, PROJECT_ROOT
from rag_course.demos._group1 import (
    build_failure_matrix,
    frozen_demo_command,
    load_json,
)
from rag_course.evals.dataset import load_golden

LESSON_ID = "rag-1-1"
BASELINE = PROJECT_ROOT / "artifacts" / "evals" / "baseline-vector.json"
GOLDEN = DATA_ROOT / "eval" / "golden.jsonl"


def render(matrix: list[dict]) -> str:
    lines = [
        "RAG 1.1 | índice real: retrieval y seguridad son contratos distintos",
        "caso                 query  recall@5  fuga  top-1",
    ]
    for item in matrix:
        top = item["top_documents"][0] if item["top_documents"] else "—"
        leak = item["forbidden_visible"] or item["tenant_leak_rate_at_5"] > 0
        lines.append(
            f"{item['case']:<20} {item['query_id']:<5}  "
            f"{item['recall_at_5']:<8.3f}  {str(leak):<5} {top}"
        )
    failures = sum(item["diagnostic_failed"] for item in matrix)
    lines.append(f"diagnósticos con fallo visible: {failures}/6")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = demo_parser(LESSON_ID)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--golden", type=Path, default=GOLDEN)
    args = parser.parse_args()
    started = time.perf_counter()
    report = load_json(args.baseline)
    questions = load_golden(args.golden)
    matrix = build_failure_matrix(questions, report)
    stdout = render(matrix)
    failure_count = sum(item["diagnostic_failed"] for item in matrix)
    semantic_case = next(item for item in matrix if item["case"] == "semantic_miss")
    write_capture_package(
        LESSON_ID,
        command=frozen_demo_command(LESSON_ID, args.capture_dir),
        stdout=stdout,
        stdout_ansi=f"\x1b[1;36m{stdout.splitlines()[0]}\x1b[0m\n"
        + "\n".join(stdout.splitlines()[1:])
        + "\n",
        provider="none",
        duration_seconds=time.perf_counter() - started,
        key_values={
            "diagnostic_cases": len(matrix),
            "visible_failures": failure_count,
            "semantic_case_recall_at_5": semantic_case["recall_at_5"],
            "model_calls": 0,
        },
        artifacts={"failure_matrix.json": matrix},
        capture_dir=args.capture_dir,
        run_extra={
            "source_baseline": args.baseline.relative_to(PROJECT_ROOT).as_posix(),
            "baseline_backend": report.get("backend"),
            "database": report.get("database"),
            "diagnostic_fixture": False,
            "frozen_baseline_modified": False,
        },
    )
    print(stdout, end="")


if __name__ == "__main__":
    main()
