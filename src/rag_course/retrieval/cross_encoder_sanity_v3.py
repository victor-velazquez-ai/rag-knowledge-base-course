"""Sanity check v3: tres pares gold/unrelated antes de comparar rerankers."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from fastembed.rerank.cross_encoder import TextCrossEncoder

from rag_course.config import ARTIFACTS_ROOT, CACHE_ROOT, DATA_ROOT
from rag_course.db import server_info
from rag_course.demos._group2_runtime import guarded_capture
from rag_course.demos._group2_support import CourseChunk, load_chunks, load_golden_rows
from rag_course.manifests import sha256_file, write_json
from rag_course.retrieval.models import RetrievalCandidate
from rag_course.retrieval.rerank import CROSS_ENCODER_MODEL, cross_encoder_scores

BENCHMARK_ID = "cross-encoder-sanity-v3"
SANITY_QUERY_IDS = ("q01", "q02", "q03")
UNRELATED_DOCUMENTS = {
    "NSH-HR-101": "NSH-FAC-120",
    "NSH-IT-220": "NSH-FIN-210",
    "NSH-FAC-120": "NSH-TRN-110",
}
DEFAULT_OUTPUT = ARTIFACTS_ROOT / "benchmarks" / "cross-encoder-sanity-v3.json"


@dataclass(frozen=True)
class SanityPair:
    query_id: str
    question: str
    gold: CourseChunk
    unrelated: CourseChunk


def _candidate(chunk: CourseChunk) -> RetrievalCandidate:
    return RetrievalCandidate(
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        tenant_id=chunk.tenant_id,
        text=chunk.page_content,
        embed_text=chunk.embed_text,
        page_start=chunk.page_start,
        page_end=chunk.page_end,
        allowed_roles=chunk.allowed_roles,
    )


def select_sanity_pairs(
    rows: list[dict],
    chunks: list[CourseChunk],
) -> list[SanityPair]:
    """Usa IDs y documentos predeclarados; no mira scores ni rankings."""
    rows_by_id = {str(row["query_id"]): row for row in rows}
    chunks_by_id = {chunk.chunk_id: chunk for chunk in chunks}
    chunks_by_document: dict[str, list[CourseChunk]] = {}
    for chunk in chunks:
        chunks_by_document.setdefault(chunk.document_id, []).append(chunk)
    for document_chunks in chunks_by_document.values():
        document_chunks.sort(key=lambda chunk: (chunk.page_start, chunk.chunk_id))

    pairs: list[SanityPair] = []
    for query_id in SANITY_QUERY_IDS:
        row = rows_by_id.get(query_id)
        if row is None or row.get("expected_status") != "answered":
            raise ValueError(f"{query_id} no es una pregunta contestable del eval congelado.")
        gold = next(
            (chunks_by_id[item] for item in row.get("gold_chunk_ids", ()) if item in chunks_by_id),
            None,
        )
        if gold is None:
            raise ValueError(f"{query_id} no tiene un gold_chunk_id resoluble.")
        unrelated_document = UNRELATED_DOCUMENTS.get(gold.document_id)
        if unrelated_document is None or unrelated_document not in chunks_by_document:
            raise ValueError(
                f"No hay documento unrelated predeclarado para {query_id}/{gold.document_id}."
            )
        unrelated = chunks_by_document[unrelated_document][0]
        pairs.append(
            SanityPair(
                query_id=query_id,
                question=str(row["question"]),
                gold=gold,
                unrelated=unrelated,
            )
        )
    return pairs


def score_sanity_pairs(encoder: TextCrossEncoder, pairs: list[SanityPair]) -> list[dict]:
    cases = []
    for pair in pairs:
        gold_score, unrelated_score = cross_encoder_scores(
            pair.question,
            [_candidate(pair.gold), _candidate(pair.unrelated)],
            encoder=encoder,
        )
        cases.append(
            {
                "query_id": pair.query_id,
                "question": pair.question,
                "gold_chunk_id": pair.gold.chunk_id,
                "gold_document_id": pair.gold.document_id,
                "gold_passage": pair.gold.page_content,
                "gold_raw_score": gold_score,
                "unrelated_chunk_id": pair.unrelated.chunk_id,
                "unrelated_document_id": pair.unrelated.document_id,
                "unrelated_passage": pair.unrelated.page_content,
                "unrelated_raw_score": unrelated_score,
                "margin": gold_score - unrelated_score,
                "separated": gold_score > unrelated_score,
            }
        )
    return cases


@guarded_capture(BENCHMARK_ID)
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    pairs = select_sanity_pairs(load_golden_rows(), load_chunks())
    encoder = TextCrossEncoder(
        model_name=CROSS_ENCODER_MODEL,
        cache_dir=str(CACHE_ROOT / "fastembed"),
        threads=2,
        providers=["CPUExecutionProvider"],
    )
    cases = score_sanity_pairs(encoder, pairs)
    report = {
        "benchmark_id": BENCHMARK_ID,
        "model_id": CROSS_ENCODER_MODEL,
        "runtime": "cross-encoder reranker (CPU)",
        "input_contract": {
            "left": "query",
            "right": "page_content passage text",
            "title_prefix": False,
            "manual_truncation": False,
            "embedding_context_used": False,
        },
        "selection_contract": {
            "query_ids": list(SANITY_QUERY_IDS),
            "unrelated_documents": UNRELATED_DOCUMENTS,
            "selected_before_scores": True,
        },
        "corpus_hash": json.loads((DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8"))[
            "corpus_hash"
        ],
        "eval_hash": sha256_file(DATA_ROOT / "eval" / "golden.jsonl"),
        "database": server_info(),
        "cases": cases,
        "pair_count": len(cases),
        "separated_count": sum(case["separated"] for case in cases),
        "all_separated": all(case["separated"] for case in cases),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, report)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if not report["all_separated"]:
        raise RuntimeError(
            "La sanity check no separó todos los pares; conserva el reporte e investiga la entrada."
        )


if __name__ == "__main__":
    main()
