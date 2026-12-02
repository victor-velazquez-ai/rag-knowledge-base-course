"""Valida corpus, chunks y gold set congelado sin retrieval ni red."""

from __future__ import annotations

import json
from pathlib import Path

from rag_course.evals.dataset import load_golden
from rag_course.ingestion.chunk import load_chunks
from rag_course.manifests import sha256_file, write_json

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    corpus = json.loads((ROOT / "data/corpus-manifest.json").read_text(encoding="utf-8"))
    chunks = load_chunks()
    questions = load_golden(ROOT / "data/eval/golden.jsonl")
    chunk_ids = {chunk.chunk_id for chunk in chunks}
    document_ids = {item["document_id"] for item in corpus["documents"]}
    if len(questions) != 18:
        raise SystemExit(f"gold set debe tener 18 preguntas, tiene {len(questions)}")
    for question in questions:
        missing_chunks = set(question.gold_chunk_ids) - chunk_ids
        missing_documents = set(question.gold_document_ids) - document_ids
        if missing_chunks or missing_documents:
            raise SystemExit(
                f"{question.query_id}: gold inexistente chunks={missing_chunks} "
                f"docs={missing_documents}"
            )
    report = {
        "schema_version": 1,
        "corpus_hash": corpus["corpus_hash"],
        "chunks_sha256": sha256_file(ROOT / "artifacts/chunks.jsonl"),
        "eval_sha256": sha256_file(ROOT / "data/eval/golden.jsonl"),
        "document_count": len(corpus["documents"]),
        "chunk_count": len(chunks),
        "question_count": len(questions),
        "validated_against_sources": True,
    }
    write_json(ROOT / "data/eval/manifest.json", report)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
