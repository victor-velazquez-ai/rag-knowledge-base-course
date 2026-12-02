"""Benchmark v3 del cross-encoder con 12 candidatos PostgreSQL reales."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import psycopg

from rag_course.config import ARTIFACTS_ROOT, CACHE_ROOT, DATA_ROOT
from rag_course.db import database, server_info
from rag_course.demos._group2_postgres import (
    database_inventory,
    hybrid_postgres_rank,
    raw_psycopg_uri,
)
from rag_course.demos._group2_runtime import guarded_capture
from rag_course.demos._group2_support import RankedHit, load_embedding_map, load_golden_rows
from rag_course.manifests import sha256_file, write_json
from rag_course.retrieval.models import RetrievalCandidate
from rag_course.retrieval.rerank import benchmark_cross_encoder

BENCHMARK_ID = "cross-encoder-12-v3"
BENCHMARK_QUERY_ID = "q01"
DEFAULT_OUTPUT = ARTIFACTS_ROOT / "benchmarks" / "cross-encoder-12-v3.json"


def _candidate(hit: RankedHit) -> RetrievalCandidate:
    return RetrievalCandidate(
        chunk_id=hit.chunk_id,
        document_id=hit.document_id,
        tenant_id=hit.tenant_id,
        text=hit.page_content,
        embed_text=hit.embed_text or hit.page_content,
        page_start=hit.page_start,
        page_end=hit.page_end,
        dense_score=hit.dense_score,
        lexical_score=hit.lexical_score,
        rrf_score=hit.rrf_score,
    )


@guarded_capture(BENCHMARK_ID)
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    rows = {str(row["query_id"]): row for row in load_golden_rows()}
    row = rows.get(BENCHMARK_QUERY_ID)
    if row is None or row.get("expected_status") != "answered":
        raise ValueError(f"{BENCHMARK_QUERY_ID} debe ser contestable en el eval congelado.")
    embeddings = load_embedding_map()
    with database() as uri, psycopg.connect(raw_psycopg_uri(uri)) as connection:
        hits = hybrid_postgres_rank(
            connection,
            row,
            embeddings[BENCHMARK_QUERY_ID],
            limit=12,
        )["rrf"]
        if len(hits) != 12:
            raise ValueError(f"El benchmark exige 12 candidatos y PostgreSQL devolvió {len(hits)}.")
        measured = benchmark_cross_encoder(
            str(row["question"]),
            [_candidate(hit) for hit in hits],
            cache_dir=CACHE_ROOT / "fastembed",
            warm_repetitions=30,
        )
        db = {**server_info(), **database_inventory(connection)}

    report = {
        **measured.as_dict(),
        "benchmark_id": BENCHMARK_ID,
        "query_id": BENCHMARK_QUERY_ID,
        "question": row["question"],
        "candidate_selection": "q01 PostgreSQL pgvector + FTS + RRF top-12 before rerank",
        "cross_encoder_input": "query-vs-page_content-passage",
        "corpus_hash": json.loads((DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8"))[
            "corpus_hash"
        ],
        "eval_hash": sha256_file(DATA_ROOT / "eval" / "golden.jsonl"),
        "database": db,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, report)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
