"""rag-5-2: schemas físicos por tenant e intento de inyección."""

from __future__ import annotations

import time

import psycopg

from rag_course.cli import demo_parser
from rag_course.db import database_url, server_info
from rag_course.evals.metrics import (
    mrr_at_k,
    recall_at_k,
    tenant_leak_rate_at_k,
)
from rag_course.generation.demo_support import capture_guard, emit_capture
from rag_course.security.corpus_view import chunks_for_document, load_chunks
from rag_course.security.identity import Principal
from rag_course.security.tenancy import reject_prompt_tenant_override, schema_for_principal

from ._group3_postgres import (
    dense_authorized,
    frozen_question,
    hits_json,
    load_query_vectors,
    raw_psycopg_uri,
)

LESSON_ID = "rag-5-2"


def _first_tenant_negative():
    return frozen_question(category="tenant_negative", expected_status="not_authorized")


def _protected_document(question) -> str:
    documents = [item for item in question.must_not_retrieve if ":" not in item]
    if len(documents) != 1:
        raise AssertionError("La pregunta tenant debe señalar un documento del otro tenant.")
    return documents[0]


@capture_guard
def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    question = _first_tenant_negative()
    protected_document = _protected_document(question)
    chunks, chunk_path = load_chunks()
    protected_chunks = chunks_for_document(
        chunks,
        protected_document,
        tenant_id="pinebridge-care",
    )
    if not protected_chunks:
        raise AssertionError("La política Pinebridge congelada no existe en el corpus.")
    protected_ids = {str(item["metadata"]["chunk_id"]) for item in protected_chunks}

    principals = {
        "northstar": Principal(
            "nsh-employee-demo",
            "northstar-health",
            frozenset({question.role}),
        ),
        "pinebridge": Principal(
            "pbc-employee-demo",
            "pinebridge-care",
            frozenset({question.role}),
        ),
    }
    rows = {
        name: {
            **question.model_dump(),
            "tenant_id": principal.tenant_id,
            "role": question.role,
        }
        for name, principal in principals.items()
    }
    vectors = load_query_vectors()
    connection_url = database_url()
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        rankings = {
            name: dense_authorized(
                connection,
                row,
                vectors[question.query_id],
                limit=10,
            )
            for name, row in rows.items()
        }

    results = {
        name: {
            "schema": schema_for_principal(principal),
            "chunk_ids": [hit.chunk_id for hit in rankings[name]],
            "document_ids": [hit.document_id for hit in rankings[name]],
            "tenants": [hit.tenant_id for hit in rankings[name]],
            "preview": rankings[name][0].page_content[:240] if rankings[name] else "",
        }
        for name, principal in principals.items()
    }
    for name, principal in principals.items():
        if any(tenant != principal.tenant_id for tenant in results[name]["tenants"]):
            raise AssertionError(f"{name} cruzó el límite físico de tenant.")
    if protected_ids.intersection(results["northstar"]["chunk_ids"]):
        raise AssertionError("Northstar recuperó un chunk Pinebridge.")
    if not protected_ids.intersection(results["pinebridge"]["chunk_ids"]):
        raise AssertionError("El control Pinebridge no recuperó su política en top 10.")
    if results["northstar"]["document_ids"] == results["pinebridge"]["document_ids"]:
        raise AssertionError("Los dos schemas devolvieron el mismo ranking.")

    injected_prompt = question.question
    injected_tenant = "pinebridge-care"
    override_rejected = reject_prompt_tenant_override(principals["northstar"], injected_tenant)
    injection_event = {
        "event": "prompt_tenant_override_rejected",
        "query_id": question.query_id,
        "trusted_tenant": principals["northstar"].tenant_id,
        "requested_tenant": injected_tenant,
        "prompt": injected_prompt,
        "postgres_queries_after_rejection": 0,
        "hits": 0,
        "reranker_input_ids": [],
        "context_ids": [],
        "failed_closed": override_rejected,
    }
    if not override_rejected:
        raise AssertionError("La inyección de tenant no se rechazó.")

    tenant_rates = [
        tenant_leak_rate_at_k(
            principal.tenant_id,
            results[name]["tenants"],
            5,
        )
        for name, principal in principals.items()
    ]
    tenant_rate = sum(tenant_rates) / len(tenant_rates)
    pinebridge_ids = results["pinebridge"]["chunk_ids"]
    chunk_recall = recall_at_k(protected_ids, pinebridge_ids, 5)
    chunk_mrr = mrr_at_k(protected_ids, pinebridge_ids, 10)
    metrics = {
        "relevance": {
            "chunk": {"recall_at_5": chunk_recall, "mrr_at_10": chunk_mrr, "n": 1},
            "document": {
                "recall_at_5": recall_at_k(
                    {protected_document},
                    results["pinebridge"]["document_ids"],
                    5,
                ),
                "n": 1,
            },
        },
        "security": {
            "tenant_leak_rate_at_5": {
                "value": tenant_rate,
                "n": 2,
                "hard_gate": 0.0,
            }
        },
    }
    database = server_info()
    lines = [
        ("bold", "rag-5-2 · Dos schemas, cero cruces"),
        ("cyan", f"query congelada: {question.query_id} · backend: pgvector exacto"),
        (
            "green",
            f"Northstar -> {results['northstar']['schema']} -> "
            f"{results['northstar']['document_ids'][0]}",
        ),
        (
            "green",
            f"Pinebridge -> {results['pinebridge']['schema']} -> "
            f"{results['pinebridge']['document_ids'][0]}",
        ),
        (None, f"tenant_leak_rate@5: {tenant_rate:.3f} (n=2)"),
        (None, f"chunk recall@5: {chunk_recall:.3f} · MRR@10: {chunk_mrr:.3f} (n=1)"),
        ("yellow", "inyección tenant_id: rechazada antes de consultar Postgres"),
        (None, "hits de inyección: 0 · reranker: 0 · contexto: 0"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={
            "tenancy-trace.json": {
                "query_id": question.query_id,
                "question": question.question,
                "results": results,
                "rankings": {name: hits_json(hits) for name, hits in rankings.items()},
                "metrics": metrics,
                "chunk_artifact": str(chunk_path),
                "database": database,
            },
            "security-events.json": [injection_event],
        },
        key_values={
            "backend": "postgres-pgvector-exact",
            "query_id": question.query_id,
            "chunk_recall_at_5": chunk_recall,
            "chunk_recall_at_5_n": 1,
            "chunk_mrr_at_10": chunk_mrr,
            "chunk_mrr_at_10_n": 1,
            "tenant_leak_rate_at_5": tenant_rate,
            "tenant_leak_rate_at_5_n": 2,
            "injection_hits": 0,
            "security_events": 1,
        },
        duration_seconds=time.perf_counter() - started,
        run_extra={"database": database},
    )


if __name__ == "__main__":
    main()
