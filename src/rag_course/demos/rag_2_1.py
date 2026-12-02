"""Lección 2.1 · recarga el JSON canónico sin repetir el parse frío."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from docling_core.types.doc import DoclingDocument

from rag_course.capture import write_capture_package
from rag_course.cli import demo_parser
from rag_course.config import PROJECT_ROOT
from rag_course.demos._group1 import (
    frozen_demo_command,
    load_json,
    nested_scalar,
    resolve_document_json,
)
from rag_course.manifests import canonical_json_bytes, sha256_bytes, sha256_file

LESSON_ID = "rag-2-1"
BENCHMARK = PROJECT_ROOT / "artifacts" / "benchmarks" / "docling-cold-parse.json"
DOCUMENT_ID = "NSH-COMP-310"


def benchmark_entry(benchmark: dict[str, Any]) -> dict[str, Any]:
    try:
        return next(
            dict(entry)
            for entry in benchmark.get("pdfs", [])
            if entry.get("document_id") == DOCUMENT_ID
        )
    except StopIteration:
        raise ValueError(f"El benchmark frío no contiene {DOCUMENT_ID}.") from None


def inspect_cached_document(
    benchmark: dict[str, Any], document_path: Path
) -> tuple[dict[str, Any], DoclingDocument]:
    expected_hash = nested_scalar(
        benchmark,
        {"document_json_sha256", "cached_json_sha256", "json_sha256"},
    )
    if not isinstance(expected_hash, str) or len(expected_hash) != 64:
        raise ValueError("El benchmark frío no registra el SHA-256 del document.json.")
    raw_hash = sha256_file(document_path)
    document = DoclingDocument.load_from_json(document_path)
    first_dump = document.model_dump(mode="json", by_alias=True)
    first_hash = sha256_bytes(canonical_json_bytes(first_dump))
    reloaded = DoclingDocument.model_validate_json(
        document.model_dump_json(by_alias=True, exclude_none=False)
    )
    reload_hash = sha256_bytes(
        canonical_json_bytes(reloaded.model_dump(mode="json", by_alias=True))
    )
    result = {
        "document_json_sha256": raw_hash,
        "benchmark_document_json_sha256": expected_hash,
        "benchmark_hash_matches": raw_hash == expected_hash,
        "loaded_semantic_sha256": first_hash,
        "reloaded_semantic_sha256": reload_hash,
        "reload_hash_matches": first_hash == reload_hash,
        "pages": len(document.pages),
        "tables": len(document.tables),
    }
    if not result["benchmark_hash_matches"] or not result["reload_hash_matches"]:
        raise ValueError("El DoclingDocument cacheado no conserva los hashes esperados.")
    return result, document


def _number(benchmark: dict[str, Any], *names: str) -> float | None:
    value = nested_scalar(benchmark, set(names))
    return round(float(value), 3) if value is not None else None


def _integer(benchmark: dict[str, Any], *names: str) -> int | None:
    value = nested_scalar(benchmark, set(names))
    return int(value) if value is not None else None


def render(result: dict[str, Any], benchmark: dict[str, Any]) -> str:
    return (
        "RAG 2.1 | DoclingDocument canónico (sin segundo parse frío)\n"
        "parse frío registrado: "
        f"{_number(benchmark, 'parse_seconds', 'duration_seconds', 'elapsed_seconds')} s\n"
        f"pico RSS registrado: {_number(benchmark, 'peak_rss_mb')} MiB\n"
        "bytes de modelos registrados: "
        f"{_integer(benchmark, 'model_artifact_bytes', 'model_bytes', 'artifact_bytes')}\n"
        f"páginas: {result['pages']} | tablas: {result['tables']}\n"
        f"SHA-256 vs benchmark: {str(result['benchmark_hash_matches']).lower()} "
        f"({result['document_json_sha256'][:12]})\n"
        f"hash tras recarga: {str(result['reload_hash_matches']).lower()} "
        f"({result['reloaded_semantic_sha256'][:12]})\n"
    )


def main() -> None:
    parser = demo_parser(LESSON_ID)
    parser.add_argument("--benchmark", type=Path, default=BENCHMARK)
    parser.add_argument("--document-json", type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    benchmark = load_json(args.benchmark)
    focused_benchmark = {**benchmark, "pdfs": [benchmark_entry(benchmark)]}
    document_path = resolve_document_json(
        benchmark, project_root=PROJECT_ROOT, explicit=args.document_json
    )
    result, _ = inspect_cached_document(focused_benchmark, document_path)
    stdout = render(result, focused_benchmark)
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
            "cold_parse_seconds": _number(
                focused_benchmark, "parse_seconds", "duration_seconds", "elapsed_seconds"
            ),
            "peak_rss_mb": _number(focused_benchmark, "peak_rss_mb"),
            "model_artifact_bytes": _integer(
                focused_benchmark, "model_artifact_bytes", "model_bytes", "artifact_bytes"
            ),
            "pages": result["pages"],
            "reload_hash_matches": result["reload_hash_matches"],
        },
        artifacts={
            "docling-cold-parse.json": benchmark,
            "document.json": document_path,
            "hash-comparison.json": result,
        },
        capture_dir=args.capture_dir,
        run_extra={
            "source_document_json": document_path.relative_to(PROJECT_ROOT).as_posix(),
            "cold_parse_repeated": False,
        },
    )
    print(stdout, end="")


if __name__ == "__main__":
    main()
