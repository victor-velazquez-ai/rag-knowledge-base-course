"""Valida corpus, chunks y gold set congelado sin retrieval ni red."""

from __future__ import annotations

import json
import re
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
    if corpus["document_count"] != 44 or corpus["tenant_counts"] != {
        "northstar-health": 34,
        "pinebridge-care": 10,
    }:
        raise SystemExit("El manifest no contiene el inventario de 44 documentos.")
    if not 700 <= len(chunks) <= 1200:
        raise SystemExit(f"chunks fuera del rango 700–1,200: {len(chunks)}")
    if len(questions) != 50:
        raise SystemExit(f"gold set debe tener 50 preguntas, tiene {len(questions)}")
    for question in questions:
        missing_chunks = set(question.gold_chunk_ids) - chunk_ids
        missing_required = set(question.required_chunk_ids) - chunk_ids
        missing_confusers = set(question.confuser_chunk_ids) - chunk_ids
        missing_documents = set(question.gold_document_ids) - document_ids
        missing_forbidden = set(question.must_not_retrieve) - chunk_ids - document_ids
        if question.expected_status == "answered" and (
            not question.gold_chunk_ids or not question.gold_document_ids
        ):
            raise SystemExit(f"{question.query_id}: contestable sin gold chunk/documento")
        if (
            missing_chunks
            or missing_required
            or missing_confusers
            or missing_documents
            or missing_forbidden
        ):
            raise SystemExit(
                f"{question.query_id}: gold inexistente chunks={missing_chunks} "
                f"required={missing_required} confusers={missing_confusers} "
                f"docs={missing_documents} forbidden={missing_forbidden}"
            )
    frozen_text = (ROOT / "data/eval/FROZEN.md").read_text(encoding="utf-8")
    frozen_hash = re.search(r"SHA-256 `golden\.jsonl`: `([0-9a-f]{64})`", frozen_text)
    actual_eval_hash = sha256_file(ROOT / "data/eval/golden.jsonl")
    if frozen_hash is None or frozen_hash.group(1) != actual_eval_hash:
        raise SystemExit("FROZEN.md no coincide con golden.jsonl")
    report = {
        "schema_version": 1,
        "corpus_hash": corpus["corpus_hash"],
        "chunks_sha256": sha256_file(ROOT / "artifacts/chunks.jsonl"),
        "eval_sha256": actual_eval_hash,
        "document_count": len(corpus["documents"]),
        "chunk_count": len(chunks),
        "question_count": len(questions),
        "answerable_count": sum(q.expected_status == "answered" for q in questions),
        "unanswerable_count": sum(q.expected_status != "answered" for q in questions),
        "validated_against_sources": True,
    }
    write_json(ROOT / "data/eval/manifest.json", report)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
