"""Una llamada OpenAI cacheada para corpus, eval y revisión staged."""

from __future__ import annotations

import json

import numpy as np

from rag_course.budget import OpenAILedger, budgeted_openai_embeddings
from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT
from rag_course.evals.dataset import load_golden
from rag_course.ingestion.chunk import load_chunks
from rag_course.manifests import sha256_file, sha256_text, write_json

OUTPUT = ARTIFACTS_ROOT / "embeddings"


def main() -> None:
    chunks = load_chunks()
    questions = load_golden(DATA_ROOT / "eval/golden.jsonl")
    update = json.loads((DATA_ROOT / "updates/NSH-IT-220-2026.3.json").read_text(encoding="utf-8"))
    groups = {
        "chunks": [(chunk.chunk_id, chunk.embed_text) for chunk in chunks],
        "questions": [(question.query_id, question.question) for question in questions],
        "update": [(chunk["chunk_id"], chunk["embed_text"]) for chunk in update["chunks"]],
    }
    flattened = [item for group in groups.values() for item in group]
    result = budgeted_openai_embeddings(
        [text for _, text in flattened],
        lesson_id="data-backbone-embeddings",
        lesson_cap_usd=0.01,
    )
    manifest_path = OUTPUT / "manifest.json"
    if result.cache_hit and manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        group_files_exist = all(
            (ARTIFACTS_ROOT.parent / group["path"]).exists()
            for group in existing.get("groups", {}).values()
        )
        if (
            existing.get("request_hash") == result.request_hash
            and existing.get("dimensions") == result.dimensions
            and group_files_exist
        ):
            print(
                json.dumps(
                    {
                        "model": result.model_id,
                        "dimensions": result.dimensions,
                        "count": len(flattened),
                        "cache_hit": True,
                        "cost_usd": 0.0,
                        "artifact_manifest_reused": True,
                    },
                    indent=2,
                )
            )
            return
    OUTPUT.mkdir(parents=True, exist_ok=True)
    offset = 0
    group_manifests = {}
    for name, items in groups.items():
        vectors = np.asarray(result.vectors[offset : offset + len(items)], dtype=np.float32)
        path = OUTPUT / f"{name}.npy"
        np.save(path, vectors, allow_pickle=False)
        group_manifests[name] = {
            "path": path.relative_to(ARTIFACTS_ROOT.parent).as_posix(),
            "sha256": sha256_file(path),
            "count": len(items),
            "entries": [
                {"id": item_id, "index": index, "text_sha256": sha256_text(text)}
                for index, (item_id, text) in enumerate(items)
            ],
        }
        offset += len(items)
    manifest = {
        "schema_version": 1,
        "provider": "openai",
        "model": result.model_id,
        "dimensions": result.dimensions,
        "request_hash": result.request_hash,
        "cache_hit": result.cache_hit,
        "input_tokens": result.input_tokens,
        "cost_usd": result.cost_usd,
        "groups": group_manifests,
        "ledger_total_usd": OpenAILedger().snapshot()["total_cost_usd"],
    }
    write_json(manifest_path, manifest)
    print(
        json.dumps(
            {
                "model": result.model_id,
                "dimensions": result.dimensions,
                "count": len(flattened),
                "cache_hit": result.cache_hit,
                "cost_usd": result.cost_usd,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
