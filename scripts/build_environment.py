"""Sella versiones, hashes y límites medidos sin incluir secretos o rutas personales."""

from __future__ import annotations

import json
import platform
from importlib.metadata import version

import psutil
import torch

from rag_course.budget import OpenAILedger
from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT, PROJECT_ROOT, package_versions
from rag_course.manifests import git_state, sha256_file, write_json

DOCKER_IMAGE = (
    "pgvector/pgvector:0.8.7-pg18-bookworm@"
    "sha256:38681dc6eaf55308e2a4c6de392d131652dcfac70e1263e35cd9b5ea3fe39782"
)


def main() -> None:
    docling = json.loads(
        (ARTIFACTS_ROOT / "benchmarks/docling-cold-parse.json").read_text(encoding="utf-8")
    )
    embeddings = json.loads(
        (ARTIFACTS_ROOT / "embeddings/manifest.json").read_text(encoding="utf-8")
    )
    database_capture_path = ARTIFACTS_ROOT / "captures/rag-2-4/run.json"
    database_capture = (
        json.loads(database_capture_path.read_text(encoding="utf-8"))
        if database_capture_path.exists()
        else {}
    )
    database_info = database_capture.get("database") or {}
    payload = {
        "schema_version": 1,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {
            **package_versions(),
            "torch": version("torch"),
            "torchvision": version("torchvision"),
            "embedded-postgres": version("embedded-postgres"),
        },
        "torch": {
            "build": torch.__version__,
            "cuda_available": torch.cuda.is_available(),
            "source": "https://download.pytorch.org/whl/cpu",
        },
        "memory_total_mb": round(psutil.virtual_memory().total / 1024**2, 3),
        "corpus_hash": json.loads((DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8"))[
            "corpus_hash"
        ],
        "eval_hash": sha256_file(DATA_ROOT / "eval/golden.jsonl"),
        "chunks_hash": sha256_file(ARTIFACTS_ROOT / "chunks.jsonl"),
        "embeddings_manifest_hash": sha256_file(ARTIFACTS_ROOT / "embeddings/manifest.json"),
        "embedding_model": embeddings["model"],
        "embedding_dimensions": embeddings["dimensions"],
        "docling": {
            "version": docling["docling_version"],
            "model_artifact_bytes": docling["model_artifact_bytes"],
            "peak_rss_mb": max(item["peak_rss_mb"] for item in docling["pdfs"]),
            "total_wall_seconds": sum(item["wall_seconds"] for item in docling["pdfs"]),
        },
        "postgres_recording": (
            {
                "status": "ok",
                "package": "embedded-postgres==18.6.3",
                "server_version": database_info["server_version"],
                "pgvector_extversion": database_info["pgvector_extversion"],
                "peak_rss_mb": database_info["peak_rss_mb"],
                "capture": "artifacts/captures/rag-2-4/run.json",
            }
            if database_info.get("server_version")
            else {
                "status": "not_captured",
                "package": "embedded-postgres==18.6.3",
                "server_version": None,
                "pgvector_extversion": None,
                "peak_rss_mb": None,
            }
        ),
        "compose_image": DOCKER_IMAGE,
        "openai_ledger": {
            "total_cost_usd": OpenAILedger().snapshot()["total_cost_usd"],
            "hard_cap_usd": 1.5,
        },
        **git_state(PROJECT_ROOT),
    }
    write_json(ARTIFACTS_ROOT / "environment.json", payload)
    print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
