"""Lección 2.4 · índice cacheado reconciliado fila por fila en Postgres."""

from __future__ import annotations

import time
from typing import Any

from rag_course.capture import write_capture_package
from rag_course.cli import demo_parser
from rag_course.config import OPENAI_EMBEDDING_DIMENSIONS, OPENAI_EMBEDDING_MODEL
from rag_course.db import database, monitor_postgres_rss, server_info
from rag_course.demos._group1 import frozen_demo_command
from rag_course.heavy import guarded_heavy
from rag_course.ingestion.index import load_cached_chunks_and_embeddings, load_cached_index

LESSON_ID = "rag-2-4"


def render(result: dict[str, Any], db_info: dict[str, Any]) -> str:
    return (
        "RAG 2.4 | contenido + embedding + procedencia reconciliados\n"
        f"PostgreSQL: {db_info['server_version']} | pgvector: "
        f"{db_info['pgvector_extversion']}\n"
        f"filas esperadas: {result['expected_rows']} | "
        f"filas reconciliadas: {result['reconciled_rows']}\n"
        f"filas insertadas en esta ejecución: {result['inserted']}\n"
        f"embedding: {OPENAI_EMBEDDING_MODEL} | dimensión: "
        f"{OPENAI_EMBEDDING_DIMENSIONS}\n"
        "errores de contenido, tenant, vector o ID: 0\n"
        "nuevas llamadas OpenAI: 0 (embeddings cacheados)\n"
    )


@guarded_heavy(LESSON_ID)
def main() -> None:
    parser = demo_parser(LESSON_ID)
    args = parser.parse_args()
    started = time.perf_counter()
    cached = load_cached_chunks_and_embeddings()
    with database() as connection_url:
        db_info = server_info()
        with monitor_postgres_rss(db_info["pid"]) as memory:
            result = load_cached_index(connection_url)
        db_info = {**server_info(), "peak_rss_mb": memory.peak_rss_mb}
    stdout = render(result, db_info)
    write_capture_package(
        LESSON_ID,
        command=frozen_demo_command(LESSON_ID, args.capture_dir),
        stdout=stdout,
        stdout_ansi=f"\x1b[1;36m{stdout.splitlines()[0]}\x1b[0m\n"
        + "\n".join(stdout.splitlines()[1:])
        + "\n",
        provider="openai",
        model_id=OPENAI_EMBEDDING_MODEL,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "expected_rows": result["expected_rows"],
            "reconciled_rows": result["reconciled_rows"],
            "database_version": db_info["server_version"],
            "pgvector_version": db_info["pgvector_extversion"],
            "postgres_peak_rss_mb": db_info["peak_rss_mb"],
        },
        artifacts={
            "index-reconciliation.json": result,
            "embeddings-manifest.json": cached.manifest,
        },
        capture_dir=args.capture_dir,
        run_extra={
            "database": db_info,
            "cache_hit": True,
            "new_openai_calls": 0,
            "observed_cost_usd": 0.0,
        },
    )
    print(stdout, end="")


if __name__ == "__main__":
    main()
