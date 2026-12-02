"""Orquesta un proceso Docling frío por PDF y mide RSS pico real."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path
from typing import Any

import psutil

from rag_course.config import CACHE_ROOT, PROJECT_ROOT, available_memory_mb
from rag_course.heavy import heavy_lock
from rag_course.ingestion.parse import parse_pdf
from rag_course.manifests import sha256_file, write_json

MODEL_ROOT = CACHE_ROOT / "docling" / "models"
OUTPUT_ROOT = PROJECT_ROOT / "artifacts" / "docling"
BENCHMARK_PATH = PROJECT_ROOT / "artifacts" / "benchmarks" / "docling-cold-parse.json"


def wait_for_memory() -> float:
    while True:
        available = available_memory_mb()
        if available < 0 or available > 4000:
            return available
        print(f"available_memory_mb={available}; waiting 60s", flush=True)
        time.sleep(60)


def model_artifacts() -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for directory in sorted(path for path in MODEL_ROOT.iterdir() if path.is_dir()):
        files = [
            path
            for path in directory.rglob("*")
            if path.is_file() and ".cache" not in path.relative_to(directory).parts
        ]
        metadata = list(directory.rglob("*.metadata"))
        revisions = sorted(
            {
                item.read_text(encoding="utf-8").splitlines()[0]
                for item in metadata
                if item.read_text(encoding="utf-8").splitlines()
            }
        )
        records.append(
            {
                "name": directory.name,
                "source": f"https://huggingface.co/{directory.name.replace('--', '/')}",
                "revisions": revisions,
                "artifact_bytes": sum(path.stat().st_size for path in files),
                "file_count": len(files),
                "files": [
                    {
                        "path": path.relative_to(directory).as_posix(),
                        "bytes": path.stat().st_size,
                        "sha256": sha256_file(path),
                    }
                    for path in files
                ],
            }
        )
    return records


def run_child(pdf: Path) -> dict[str, Any]:
    available = wait_for_memory()
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--child",
        "--pdf",
        str(pdf),
    ]
    env = os.environ.copy()
    env.update(
        {
            "HF_HOME": str(CACHE_ROOT / "huggingface"),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "DOCLING_ARTIFACTS_PATH": str(MODEL_ROOT),
            "OMP_NUM_THREADS": "2",
        }
    )
    started = time.perf_counter()
    process = subprocess.Popen(
        command,
        cwd=PROJECT_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    peak_rss = 0
    tracked = psutil.Process(process.pid)
    while process.poll() is None:
        try:
            processes = [tracked, *tracked.children(recursive=True)]
            peak_rss = max(peak_rss, sum(item.memory_info().rss for item in processes))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
        time.sleep(0.05)
    stdout, stderr = process.communicate()
    wall = time.perf_counter() - started
    if process.returncode != 0:
        raise RuntimeError(f"Docling falló para {pdf.name}:\n{stderr}\n{stdout}")
    payload = json.loads(stdout.strip().splitlines()[-1])
    return {
        **payload,
        "wall_seconds": round(wall, 6),
        "peak_rss_mb": round(peak_rss / 1024**2, 3),
        "available_memory_mb_before": available,
        "stderr": stderr,
    }


def orchestrate(only: set[str] | None = None) -> None:
    corpus = json.loads((PROJECT_ROOT / "data" / "corpus-manifest.json").read_text())
    existing: dict[str, Any] = {}
    if BENCHMARK_PATH.exists():
        previous = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
        existing = {item["document_id"]: item for item in previous.get("pdfs", [])}
    for item in corpus["documents"]:
        if only and item["document_id"] not in only:
            continue
        print(f"cold-parse {item['document_id']} ({item['target_pages']} pages)", flush=True)
        existing[item["document_id"]] = run_child(PROJECT_ROOT / item["pdf_path"])
        report = {
            "schema_version": 1,
            "docling_version": version("docling"),
            "configuration": {
                "device": "cpu",
                "threads": 2,
                "queue_max_size": 1,
                "max_concurrent_results": 1,
                "ocr": False,
                "models": ["layout", "tableformer"],
            },
            "model_artifacts": model_artifacts(),
            "pdfs": [existing[key] for key in sorted(existing)],
        }
        report["model_artifact_bytes"] = sum(
            model["artifact_bytes"] for model in report["model_artifacts"]
        )
        write_json(BENCHMARK_PATH, report)
    print(json.dumps({"parsed": len(existing), "benchmark": str(BENCHMARK_PATH)}))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    if args.child:
        if not args.pdf:
            raise SystemExit("--child requiere --pdf")
        print(json.dumps(parse_pdf(args.pdf, OUTPUT_ROOT), ensure_ascii=False))
        return
    with heavy_lock("docling-cold-parse-v3"):
        orchestrate(set(args.only) if args.only else None)


if __name__ == "__main__":
    main()
