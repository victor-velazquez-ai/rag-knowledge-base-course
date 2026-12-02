"""rag-6-1: retrieval PostgreSQL, presupuesto y citas por claim."""

from __future__ import annotations

import json
import time
from typing import Any

import psycopg

from rag_course.cli import demo_parser
from rag_course.db import database_url, server_info
from rag_course.generation.answer import generate_grounded_answer
from rag_course.generation.citations import Citation, Claim, validate_citations
from rag_course.generation.context import Passage, build_context, estimate_tokens
from rag_course.generation.demo_support import emit_capture
from rag_course.providers import choose_provider, create_chat_model, provider_identity
from rag_course.testing import DeterministicChat

from ._group3_postgres import (
    dense_authorized,
    evaluate_postgres_rankings,
    fts_authorized,
    hits_json,
    load_frozen_questions,
    load_query_vectors,
    raw_psycopg_uri,
    rrf_database_hits,
)

LESSON_ID = "rag-6-1"


def _lesson_question():
    candidates = [
        question
        for question in load_frozen_questions()
        if question.expected_status == "answered"
        and any(
            token in question.category.casefold()
            for token in ("exact", "code", "form", "identifier")
        )
    ]
    if not candidates:
        raise LookupError("El eval v2 no contiene una pregunta exacta para rag-6-1.")
    return candidates[0]


def _offline_payload(context) -> str:
    entry = context.entries[0]
    passage = entry.passage
    return json.dumps(
        {
            "status": "answered",
            "answer": "The cited internal passage states the requested requirement.",
            "claims": [
                {
                    "text": "The cited internal passage states the requested requirement.",
                    "citations": [
                        {
                            "ref": entry.ref,
                            "document_id": passage.document_id,
                            "revision": passage.revision,
                            "page": passage.page_start,
                            "span_id": entry.span_id,
                        }
                    ],
                }
            ],
        }
    )


def _generate(question: str, context, model) -> tuple[Any, int]:
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            return generate_grounded_answer(question, context, model), attempt
        except (ValueError, json.JSONDecodeError) as exc:
            last_error = exc
    raise RuntimeError(f"La generación grounded falló tras dos reintentos: {last_error}")


def main() -> None:
    parser = demo_parser(LESSON_ID, accepts_provider=True)
    args = parser.parse_args()
    started = time.perf_counter()
    question = _lesson_question()
    vectors = load_query_vectors()
    connection_url = database_url()
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        dense = dense_authorized(
            connection,
            question.model_dump(),
            vectors[question.query_id],
            limit=10,
        )
        lexical = fts_authorized(connection, question.model_dump(), limit=10)
    fused = rrf_database_hits([dense, lexical], limit=10)
    if not fused:
        raise AssertionError("PostgreSQL no devolvió contexto autorizado.")

    passages = [Passage.from_mapping(hit.as_chunk()) for hit in fused[:5]]
    duplicate = Passage(
        chunk_id=f"{passages[0].chunk_id}:duplicate",
        document_id=passages[0].document_id,
        revision=passages[0].revision,
        page_start=passages[0].page_start,
        page_end=passages[0].page_end,
        text=passages[0].text,
        span_id=f"{passages[0].chunk_id}:duplicate",
    )
    oversized = Passage(
        chunk_id="synthetic-budget-overflow",
        document_id=passages[0].document_id,
        revision=passages[0].revision,
        page_start=passages[0].page_start,
        page_end=passages[0].page_end,
        text=(passages[0].text + " ") * 20,
        span_id="synthetic-budget-overflow",
    )
    first_two = passages[:2]
    token_budget = max(
        200,
        sum(estimate_tokens(item.text) + 50 for item in first_two),
    )
    context = build_context(
        [passages[0], duplicate, *passages[1:], oversized],
        token_budget=token_budget,
    )
    if not context.entries or not context.discarded:
        raise AssertionError("La demo debe mostrar spans enviados y descartados.")

    provider = "offline-fake"
    if args.offline:
        model = DeterministicChat((_offline_payload(context),))
    else:
        provider = choose_provider(args.provider)
        model = create_chat_model(provider, max_tokens=512)
    answer, attempts = _generate(question.question, context, model)

    discarded_id = context.discarded[-1].chunk_id
    invalid_claim = Claim(
        "This claim cites a passage that was not sent.",
        (
            Citation(
                "S999",
                passages[0].document_id,
                passages[0].revision,
                passages[0].page_start,
                discarded_id,
            ),
        ),
    )
    rejected = not validate_citations([invalid_claim], context).valid
    if not rejected:
        raise AssertionError("Una cita a un span descartado fue aceptada.")

    eval_report = evaluate_postgres_rankings(
        [question],
        {question.query_id: fused},
        statuses={question.query_id: "answered"},
    )
    aggregates = eval_report["aggregates"]
    chunk_recall = aggregates["recall_at_5"]
    chunk_mrr = aggregates["mrr_at_10"]
    database = server_info()
    identity = provider_identity(provider) if provider != "offline-fake" else {}
    model_id = answer.model_id or str(identity.get("model") or "deterministic-fake")
    lines = [
        ("bold", "rag-6-1 · Contexto y citas por claim"),
        ("cyan", f"query congelada: {question.query_id} · pgvector + FTS + RRF"),
        ("green", f"tokens de contexto: {context.tokens_used}/{context.token_budget}"),
        (None, f"spans incluidos: {len(context.entries)} · descartados: {len(context.discarded)}"),
        ("cyan", f"citation_validity: {answer.citation_report.citation_validity:.3f}"),
        ("yellow", f"cita a span descartado rechazada: {rejected}"),
        (None, f"chunk recall@5: {chunk_recall:.3f} · MRR@10: {chunk_mrr:.3f} (n=1)"),
        (None, f"intentos de generación: {attempts}"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={
            "rankings.json": {
                "query_id": question.query_id,
                "dense": hits_json(dense),
                "fts": hits_json(lexical),
                "rrf": hits_json(fused),
            },
            "eval.json": eval_report,
            "context-manifest.json": {
                **context.as_dict(),
                "backend": "postgres-pgvector-fts-rrf",
            },
            "answer.json": answer.as_dict(),
            "citation-report.json": {
                **answer.citation_report.as_dict(),
                "discarded_citation_rejected": rejected,
                "discarded_chunk_id": discarded_id,
            },
        },
        key_values={
            "backend": "postgres-pgvector-fts-rrf",
            "query_id": question.query_id,
            "chunk_recall_at_5": chunk_recall,
            "chunk_recall_at_5_n": aggregates["recall_at_5_n"],
            "chunk_mrr_at_10": chunk_mrr,
            "chunk_mrr_at_10_n": aggregates["mrr_at_10_n"],
            "context_tokens_used": context.tokens_used,
            "context_token_budget": context.token_budget,
            "included_spans": len(context.entries),
            "citation_validity": answer.citation_report.citation_validity,
            "discarded_citation_rejected": rejected,
        },
        duration_seconds=time.perf_counter() - started,
        provider=provider,
        model_id=model_id,
        run_extra={
            "database": database,
            "generation_attempts": attempts,
            "metrics_narratable_as_api": provider not in {"claude-sub", "offline-fake"},
        },
        mirror=not args.offline,
    )


if __name__ == "__main__":
    main()
