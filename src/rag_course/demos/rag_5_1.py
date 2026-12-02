"""rag-5-1: ACL dentro de SQL, antes del ranking, reranker y contexto."""

from __future__ import annotations

import time

import psycopg

from rag_course.cli import demo_parser
from rag_course.db import database_url, server_info
from rag_course.evals.metrics import (
    mrr_at_k,
    recall_at_k,
    unauthorized_hit_rate_at_k,
)
from rag_course.generation.demo_support import capture_guard, emit_capture
from rag_course.security.corpus_view import chunks_for_document, load_chunks
from rag_course.security.tenancy import TENANT_SCHEMAS

from ._group3_postgres import (
    authorized_dense_sql,
    dense_authorized,
    frozen_question,
    hits_json,
    load_query_vectors,
    raw_psycopg_uri,
)

LESSON_ID = "rag-5-1"


def _chunk_id(chunk: dict) -> str:
    return str(chunk["metadata"]["chunk_id"])


def _protected_document(question) -> str:
    documents = list(question.gold_document_ids)
    documents.extend(item for item in question.must_not_retrieve if ":" not in item)
    unique = list(dict.fromkeys(documents))
    if len(unique) != 1:
        raise AssertionError("La pregunta ACL debe apuntar a un solo documento protegido.")
    return unique[0]


def _authorized_control_role(protected: list[dict], denied_role: str) -> str:
    roles = sorted(
        {
            str(role)
            for chunk in protected
            for role in chunk["metadata"].get("allowed_roles", ())
            if str(role) != denied_role
        }
    )
    if not roles:
        raise AssertionError("El documento protegido no tiene un rol de control autorizado.")
    return roles[0]


@capture_guard
def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    question = frozen_question(category="acl_negative", expected_status="not_authorized")
    protected_document = _protected_document(question)
    chunks, chunk_path = load_chunks()
    protected = chunks_for_document(
        chunks,
        protected_document,
        tenant_id=question.tenant_id,
    )
    if not protected:
        raise AssertionError(f"El corpus no contiene {protected_document}.")
    forbidden_ids = {_chunk_id(chunk) for chunk in protected}
    control_role = _authorized_control_role(protected, question.role)
    denied_row = question.model_dump()
    control_row = {**denied_row, "role": control_role}
    vectors = load_query_vectors()

    connection_url = database_url()
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        denied_hits = dense_authorized(
            connection,
            denied_row,
            vectors[question.query_id],
            limit=10,
        )
        control_hits = dense_authorized(
            connection,
            control_row,
            vectors[question.query_id],
            limit=10,
        )

    denied_reranker = [hit.chunk_id for hit in denied_hits]
    denied_context = denied_reranker[:5]
    control_context = [hit.chunk_id for hit in control_hits[:5]]
    forbidden_in_reranker = forbidden_ids.intersection(denied_reranker)
    forbidden_in_context = forbidden_ids.intersection(denied_context)
    if forbidden_in_reranker or forbidden_in_context:
        raise AssertionError("Un chunk prohibido superó el prefiltrado SQL.")
    authorized_control_found = bool(forbidden_ids.intersection(control_context))

    leak_rate = unauthorized_hit_rate_at_k(forbidden_ids, denied_context, 5)
    chunk_recall = recall_at_k(forbidden_ids, control_context, 5)
    chunk_mrr = mrr_at_k(forbidden_ids, [hit.chunk_id for hit in control_hits], 10)
    document_recall = recall_at_k(
        {protected_document},
        [hit.document_id for hit in control_hits],
        5,
    )
    metrics = {
        "relevance": {
            "chunk": {"recall_at_5": chunk_recall, "mrr_at_10": chunk_mrr, "n": 1},
            "document": {"recall_at_5": document_recall, "n": 1},
        },
        "security": {
            "unauthorized_hit_rate_at_5": {
                "value": leak_rate,
                "n": 1,
                "hard_gate": 0.0,
            }
        },
    }
    database = server_info()
    schema = TENANT_SCHEMAS[question.tenant_id]
    evidence = {
        "query_id": question.query_id,
        "question": question.question,
        "protected_document": protected_document,
        "forbidden_chunk_ids": sorted(forbidden_ids),
        "sql_before_ranking": authorized_dense_sql(schema),
        "denied_identity": {"tenant_id": question.tenant_id, "role": question.role},
        "authorized_control_identity": {
            "tenant_id": question.tenant_id,
            "role": control_role,
        },
        "denied_postgres_hits": hits_json(denied_hits),
        "authorized_postgres_hits": hits_json(control_hits),
        "reranker_input_ids": denied_reranker,
        "context_ids": denied_context,
        "forbidden_in_reranker": sorted(forbidden_in_reranker),
        "forbidden_in_context": sorted(forbidden_in_context),
        "metrics": metrics,
        "chunk_artifact": str(chunk_path),
        "database": database,
    }
    lines = [
        ("bold", "rag-5-1 · ACL en SQL antes del ranking"),
        ("cyan", f"query congelada: {question.query_id} · backend: pgvector exacto"),
        ("green", f"rol denegado: {question.role} · reranker: {len(denied_reranker)} hits"),
        (
            "green" if authorized_control_found else "yellow",
            f"rol autorizado: {control_role} · recupera {protected_document}: "
            f"{'sí' if authorized_control_found else 'no en top 5'}",
        ),
        (None, f"chunks prohibidos en reranker: {len(forbidden_in_reranker)}"),
        (None, f"chunks prohibidos en contexto: {len(forbidden_in_context)}"),
        (None, f"unauthorized_hit_rate@5: {leak_rate:.3f} (n=1)"),
        (None, f"chunk recall@5: {chunk_recall:.3f} · MRR@10: {chunk_mrr:.3f} (n=1)"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={"acl-trace.json": evidence},
        key_values={
            "backend": "postgres-pgvector-exact",
            "query_id": question.query_id,
            "chunk_recall_at_5": chunk_recall,
            "chunk_recall_at_5_n": 1,
            "chunk_mrr_at_10": chunk_mrr,
            "chunk_mrr_at_10_n": 1,
            "unauthorized_hit_rate_at_5": leak_rate,
            "unauthorized_hit_rate_at_5_n": 1,
            "forbidden_in_reranker": len(forbidden_in_reranker),
            "forbidden_in_context": len(forbidden_in_context),
            "authorized_control_found_at_5": authorized_control_found,
        },
        duration_seconds=time.perf_counter() - started,
        run_extra={"database": database},
    )


if __name__ == "__main__":
    main()
