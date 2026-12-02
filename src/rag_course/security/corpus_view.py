"""Lectura normalizada del artefacto de chunks para las demos 5–7."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rag_course.config import ARTIFACTS_ROOT


def _records(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    payload = json.loads(text)
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("chunks", "records", "documents"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
    return []


def _looks_like_chunks(records: list[dict[str, Any]]) -> bool:
    if not records:
        return False
    sample = records[0]
    metadata = sample.get("metadata", sample)
    return "chunk_id" in metadata and "document_id" in metadata


def chunk_artifact_path(root: Path | None = None) -> Path:
    base = root or ARTIFACTS_ROOT
    preferred = (
        base / "chunks" / "chunks.jsonl",
        base / "docling" / "chunks.jsonl",
        base / "ingestion" / "chunks.jsonl",
        base / "chunks.jsonl",
    )
    candidates = [path for path in preferred if path.exists()]
    candidates.extend(
        path
        for path in sorted(base.rglob("*chunk*.json*"))
        if path not in candidates and "captures" not in path.parts
    )
    for path in candidates:
        try:
            if _looks_like_chunks(_records(path)):
                return path
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
    raise FileNotFoundError("No se encontró el artefacto canónico de chunks.")


def load_chunks(root: Path | None = None) -> tuple[list[dict[str, Any]], Path]:
    path = chunk_artifact_path(root)
    normalised: list[dict[str, Any]] = []
    for record in _records(path):
        raw_metadata = record.get("metadata", record)
        metadata = dict(raw_metadata)
        text = record.get("page_content", record.get("text", record.get("content", "")))
        normalised.append(
            {
                "page_content": str(text),
                "metadata": metadata,
                "score": record.get("score"),
            }
        )
    return normalised, path


def chunks_for_document(
    chunks: list[dict[str, Any]],
    document_id: str,
    *,
    tenant_id: str | None = None,
) -> list[dict[str, Any]]:
    selected = []
    for chunk in chunks:
        metadata = chunk["metadata"]
        if metadata.get("document_id") != document_id:
            continue
        if tenant_id and metadata.get("tenant_id") != tenant_id:
            continue
        selected.append(chunk)
    return selected
