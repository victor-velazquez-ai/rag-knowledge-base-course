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
    report_rows,
    validate_baseline,
    validate_frozen_hashes,
)
from rag_course.evals.dataset import load_golden
from rag_course.heavy import guarded_heavy

LESSON_ID = "rag-1-1"
BASELINE = PROJECT_ROOT / "artifacts" / "evals" / "demo-rag.json"
GOLDEN = DATA_ROOT / "eval" / "golden.jsonl"
CORPUS_MANIFEST = DATA_ROOT / "corpus-manifest.json"


def render(matrix: list[dict]) -> str:
    lines = [
        "RAG 1.1 | demo-rag compartido: dense, sin ACL, tenant ni abstención",
        "caso                         query  chunk R@5  fuga   top-1",
    ]
    for item in matrix:
        top = item["top_documents"][0] if item["top_documents"] else "—"
        lines.append(
            f"{item['case']:<28} {item['query_id']:<5}  "
            f"{item['chunk_recall_at_5']:<10.3f} {str(item['leak']):<6} {top}"
        )
    failures = sum(item["diagnostic_failed"] for item in matrix)
    lines.append(f"diagnósticos con fallo visible: {failures}/6")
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
    questions = load_golden(args.golden)
    if len(questions) != len(report_rows(report)):
        raise ValueError("El baseline no contiene una fila por pregunta congelada.")
    matrix = build_failure_matrix(questions, report)
    stdout = render(matrix)
    failure_count = sum(item["diagnostic_failed"] for item in matrix)
    miss_count = sum(
        item["expected_status"] == "answered" and item["chunk_recall_at_5"] == 0 for item in matrix
    )
    leak_count = sum(item["leak"] for item in matrix)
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
            "chunk_misses": miss_count,
            "leak_cases": leak_count,
            "model_calls": 0,
        },
        artifacts={"failure_matrix.json": matrix},
        capture_dir=args.capture_dir,
        run_extra={
            "source_baseline": args.baseline.relative_to(PROJECT_ROOT).as_posix(),
            "baseline_backend": report.get("backend"),
            "database": report.get("database"),
            "shared_index": True,
            "acl_filter": False,
            "tenant_filter": False,
            "abstention": False,
            "selection": "frozen-v3-results",
        },
    )
    print(stdout, end="")


if __name__ == "__main__":
    main()
