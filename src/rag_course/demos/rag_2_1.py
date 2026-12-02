"""Lección 2.1 · recarga el JSON canónico sin repetir el parse frío."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from docling_core.types.doc import DoclingDocument

from rag_course.capture import write_capture_package
from rag_course.cli import demo_parser
from rag_course.config import DATA_ROOT, PROJECT_ROOT
from rag_course.demos._group1 import (
    frozen_demo_command,
    load_json,
    nested_scalar,
    resolve_document_json,
    validate_docling_benchmark,
)
from rag_course.heavy import guarded_heavy
from rag_course.manifests import canonical_json_bytes, sha256_bytes, sha256_file

LESSON_ID = "rag-2-1"
BENCHMARK = PROJECT_ROOT / "artifacts" / "benchmarks" / "docling-cold-parse.json"
DOCUMENT_ID = "NSH-COMP-320"
CORPUS_MANIFEST = DATA_ROOT / "corpus-manifest.json"


def benchmark_entry(benchmark: dict[str, Any]) -> dict[str, Any]:
    try:
        return next(
            dict(entry)
            for entry in benchmark.get("pdfs", [])
            if entry.get("document_id") == DOCUMENT_ID
        )
    except StopIteration:
        raise ValueError(f"El benchmark frío no contiene {DOCUMENT_ID}.") from None


def cold_parse_seconds(benchmark: dict[str, Any]) -> float:
    recorded = benchmark.get("total_wall_seconds")
    if recorded is not None:
        return round(float(recorded), 3)
    entries = benchmark.get("pdfs", [])
    if not entries:
        raise ValueError("El benchmark frío no contiene PDFs.")
    return round(sum(float(entry["wall_seconds"]) for entry in entries), 3)


def peak_rss_mb(benchmark: dict[str, Any]) -> float:
    entries = benchmark.get("pdfs", [])
    if not entries:
        raise ValueError("El benchmark frío no contiene PDFs.")
    return round(max(float(entry["peak_rss_mb"]) for entry in entries), 3)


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
        f"PDFs del parse frío v3: {len(benchmark.get('pdfs', []))}\n"
        f"tiempo total registrado: {cold_parse_seconds(benchmark)} s\n"
        f"pico RSS registrado: {peak_rss_mb(benchmark)} MiB\n"
        "bytes de modelos registrados: "
        f"{_integer(benchmark, 'model_artifact_bytes', 'model_bytes', 'artifact_bytes')}\n"
        f"documento: {DOCUMENT_ID} | páginas: {result['pages']} | tablas: {result['tables']}\n"
        f"SHA-256 vs benchmark: {str(result['benchmark_hash_matches']).lower()} "
        f"({result['document_json_sha256'][:12]})\n"
        f"hash tras recarga: {str(result['reload_hash_matches']).lower()} "
        f"({result['reloaded_semantic_sha256'][:12]})\n"
    )


@guarded_heavy(LESSON_ID)
def main() -> None:
    parser = demo_parser(LESSON_ID)
    parser.add_argument("--benchmark", type=Path, default=BENCHMARK)
    parser.add_argument("--document-json", type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    benchmark = load_json(args.benchmark)
    validate_docling_benchmark(benchmark, corpus_manifest=CORPUS_MANIFEST)
    focused_benchmark = {**benchmark, "pdfs": [benchmark_entry(benchmark)]}
    document_path = resolve_document_json(
        focused_benchmark,
        project_root=PROJECT_ROOT,
        explicit=args.document_json,
        document_id=DOCUMENT_ID,
    )
    result, _ = inspect_cached_document(focused_benchmark, document_path)
    stdout = render(result, benchmark)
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
            "cold_parse_pdf_count": len(benchmark.get("pdfs", [])),
            "cold_parse_total_seconds": cold_parse_seconds(benchmark),
            "peak_rss_mb": peak_rss_mb(benchmark),
            "model_artifact_bytes": _integer(
                benchmark, "model_artifact_bytes", "model_bytes", "artifact_bytes"
            ),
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
