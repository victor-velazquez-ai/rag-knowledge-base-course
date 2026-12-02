"""rag-3-1: dense retrieval exacto, ACL previa y evaluación congelada."""

from __future__ import annotations

import json
import time

import psycopg

from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT, OPENAI_EMBEDDING_MODEL
from rag_course.db import database, server_info
from rag_course.manifests import sha256_file

from ._group2_postgres import database_inventory, dense_pgvector_rank, raw_psycopg_uri
from ._group2_runtime import capture, evaluate_rows, guarded_capture, hit_json, print_ranking
from ._group2_support import load_embedding_map, load_golden_rows

LESSON_ID = "rag-3-1"
SECURED_BASELINE = ARTIFACTS_ROOT / "evals" / "secured-dense.json"


@guarded_capture(LESSON_ID)
def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    embeddings = load_embedding_map()
    questions = load_golden_rows()
    answerable = next(row for row in questions if row["expected_status"] == "answered")
    baseline = json.loads(SECURED_BASELINE.read_text(encoding="utf-8"))
    if baseline.get("variant") != "secured-dense":
        raise ValueError("El baseline de sección 3 no es secured-dense.")
    corpus_hash = json.loads((DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8"))[
        "corpus_hash"
    ]
    eval_hash = sha256_file(DATA_ROOT / "eval/golden.jsonl")
    if baseline["corpus_hash"] != corpus_hash or baseline["eval_hash"] != eval_hash:
        raise ValueError("El baseline secured-dense no corresponde al corpus/eval actual.")

    with database() as uri, psycopg.connect(raw_psycopg_uri(uri)) as connection:
        trace = dense_pgvector_rank(
            connection,
            answerable,
            embeddings[str(answerable["query_id"])],
            limit=10,
        )
        report = evaluate_rows(
            questions,
            lambda row: dense_pgvector_rank(
                connection,
                row,
                embeddings[str(row["query_id"])],
                limit=10,
            ),
        )
        db = {**server_info(), **database_inventory(connection)}

    aggregate = report["aggregates"]
    baseline_aggregate = baseline["aggregates"]
    comparison = {
        "baseline_path": SECURED_BASELINE.as_posix(),
        "same_corpus_hash": baseline["corpus_hash"] == corpus_hash,
        "same_eval_hash": baseline["eval_hash"] == eval_hash,
        "baseline": {
            "recall_at_5": baseline_aggregate["recall_at_5"],
            "mrr_at_10": baseline_aggregate["mrr_at_10"],
            "n": baseline_aggregate["recall_at_5_n"],
        },
        "lesson": {
            "recall_at_5": aggregate["recall_at_5"],
            "mrr_at_10": aggregate["mrr_at_10"],
            "n": aggregate["recall_at_5_n"],
        },
        "delta": {
            "recall_at_5": aggregate["recall_at_5"] - baseline_aggregate["recall_at_5"],
            "mrr_at_10": aggregate["mrr_at_10"] - baseline_aggregate["mrr_at_10"],
        },
    }
    lines = [
        "Dense retrieval exacto · PostgreSQL + pgvector",
        (
            f"query_id={answerable['query_id']} tenant={answerable['tenant_id']} "
            f"role={answerable['role']}"
        ),
        f"pregunta={answerable['question']}",
        f"db={db['server_version']} pgvector={db['pgvector_extversion']} rows={db['row_count']}",
        "backend=PGVectorStore table + pgvector cosine exacto (<=>)",
        "prefiltro=tenant_id + allowed_roles dentro de SQL, antes de ORDER BY/LIMIT",
        (
            "secured-dense baseline "
            f"recall@5={baseline_aggregate['recall_at_5']:.6f} "
            f"MRR@10={baseline_aggregate['mrr_at_10']:.6f} "
            f"n={baseline_aggregate['recall_at_5_n']}"
        ),
        *print_ranking("top-10 dense (ACL aplicada antes del ranking)", trace),
        (
            f"chunk recall@5={aggregate['recall_at_5']:.6f} "
            f"MRR@10={aggregate['mrr_at_10']:.6f} n={aggregate['recall_at_5_n']}"
        ),
        (
            f"document (secondary) recall@5={aggregate['document_recall_at_5']:.6f} "
            f"MRR@10={aggregate['document_mrr_at_10']:.6f} "
            f"n={aggregate['document_recall_at_5_n']}"
        ),
        (
            f"security unauthorized={aggregate['unauthorized_hit_rate_at_5']:.6f} "
            f"n={aggregate['unauthorized_hit_rate_at_5_n']} "
            f"tenant={aggregate['tenant_leak_rate_at_5']:.6f} "
            f"n={aggregate['tenant_leak_rate_at_5_n']}"
        ),
        "agregados=" + json.dumps(aggregate, ensure_ascii=False, sort_keys=True),
    ]
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "recall_at_5": aggregate["recall_at_5"],
            "recall_at_5_n": aggregate["recall_at_5_n"],
            "mrr_at_10": aggregate["mrr_at_10"],
            "mrr_at_10_n": aggregate["mrr_at_10_n"],
            "document_recall_at_5": aggregate["document_recall_at_5"],
            "document_mrr_at_10": aggregate["document_mrr_at_10"],
            "unauthorized_hit_rate_at_5": aggregate["unauthorized_hit_rate_at_5"],
            "unauthorized_hit_rate_at_5_n": aggregate["unauthorized_hit_rate_at_5_n"],
            "tenant_leak_rate_at_5": aggregate["tenant_leak_rate_at_5"],
            "tenant_leak_rate_at_5_n": aggregate["tenant_leak_rate_at_5_n"],
            "db_rows": db["row_count"],
            "baseline_recall_delta": comparison["delta"]["recall_at_5"],
            "baseline_mrr_delta": comparison["delta"]["mrr_at_10"],
        },
        artifacts={
            "rankings.json": {"query": answerable, "hits": [hit_json(hit) for hit in trace]},
            "eval.json": report,
            "database.json": db,
            "secured-baseline-comparison.json": comparison,
        },
        provider="openai",
        model_id=OPENAI_EMBEDDING_MODEL,
        run_extra={
            "database": db,
            "embedding_cache_only": True,
            "retrieval_backend": "pgvector-exact-pgvectorstore-table",
            "authorization": "sql-prefilter-tenant-and-role",
        },
    )


if __name__ == "__main__":
    main()
