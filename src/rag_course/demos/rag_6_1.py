"""rag-6-1: presupuesto de contexto y citas verificables por claim."""

from __future__ import annotations

import json
import time
from typing import Any

from rag_course.cli import demo_parser
from rag_course.generation.answer import generate_grounded_answer
from rag_course.generation.citations import Citation, Claim, validate_citations
from rag_course.generation.context import Passage, build_context, estimate_tokens
from rag_course.generation.demo_support import emit_capture
from rag_course.providers import choose_provider, create_chat_model, provider_identity
from rag_course.security.corpus_view import chunks_for_document, load_chunks
from rag_course.testing import DeterministicChat

LESSON_ID = "rag-6-1"


def _offline_payload(context) -> str:
    entry = context.entries[0]
    passage = entry.passage
    return json.dumps(
        {
            "status": "answered",
            "answer": "The policy requirement is stated in the cited passage.",
            "claims": [
                {
                    "text": "The policy requirement is stated in the cited passage.",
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
    for attempt in range(1, 4):  # llamada inicial + máximo dos reintentos
        try:
            return generate_grounded_answer(question, context, model), attempt
        except (ValueError, json.JSONDecodeError) as exc:
            last_error = exc
    raise RuntimeError(f"La generación grounded falló tras dos reintentos: {last_error}")


def main() -> None:
    parser = demo_parser(LESSON_ID, accepts_provider=True)
    args = parser.parse_args()
    started = time.perf_counter()
    chunks, chunk_path = load_chunks()
    source = chunks_for_document(chunks, "NSH-IT-520", tenant_id="northstar-health")
    if not source:
        raise AssertionError("NSH-IT-520 no tiene chunks para esta demo.")
    selected = next(
        (
            item
            for item in source
            if " must " in f" {item['page_content'].casefold()} "
            or " within " in f" {item['page_content'].casefold()} "
        ),
        source[0],
    )
    ranked = [Passage.from_mapping(selected)]
    duplicate = Passage(
        chunk_id=f"{ranked[0].chunk_id}:duplicate",
        document_id=ranked[0].document_id,
        revision=ranked[0].revision,
        page_start=ranked[0].page_start,
        page_end=ranked[0].page_end,
        text=ranked[0].text,
        score=ranked[0].score,
    )
    oversized = Passage(
        chunk_id="synthetic-budget-overflow",
        document_id="NSH-IT-520",
        revision=ranked[0].revision,
        page_start=ranked[0].page_start,
        page_end=ranked[0].page_end,
        text=(ranked[0].text + " ") * 20,
    )
    token_budget = sum(estimate_tokens(item.text) + 40 for item in ranked)
    context = build_context([*ranked, duplicate, oversized], token_budget=token_budget)
    if not context.entries or not context.discarded:
        raise AssertionError("El fixture debe incluir spans enviados y descartados.")

    provider = "offline-fake"
    if args.offline:
        model = DeterministicChat((_offline_payload(context),))
    else:
        provider = choose_provider(args.provider)
        model = create_chat_model(provider, max_tokens=512)
    question = "What operational requirements does this access policy state?"
    answer, attempts = _generate(question, context, model)

    discarded_id = context.discarded[-1].chunk_id
    invalid_claim = Claim(
        "This claim cites a passage that was not sent.",
        (
            Citation(
                "S999",
                "NSH-IT-520",
                ranked[0].revision,
                ranked[0].page_start,
                discarded_id,
            ),
        ),
    )
    rejected = not validate_citations([invalid_claim], context).valid
    if not rejected:
        raise AssertionError("Una cita a un span descartado fue aceptada.")

    identity = provider_identity(provider) if provider != "offline-fake" else {}
    model_id = answer.model_id or str(identity.get("model") or "deterministic-fake")
    lines = [
        ("bold", "rag-6-1 · Contexto y citas por claim"),
        ("green", f"tokens de contexto: {context.tokens_used}/{context.token_budget}"),
        (None, f"spans incluidos: {len(context.entries)} · descartados: {len(context.discarded)}"),
        ("cyan", f"citation_validity: {answer.citation_report.citation_validity:.3f}"),
        ("cyan", f"citation_coverage: {answer.citation_report.citation_coverage:.3f}"),
        ("yellow", f"cita a span descartado rechazada: {rejected}"),
        (None, f"intentos de generación: {attempts}"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={
            "context-manifest.json": {
                **context.as_dict(),
                "chunk_artifact": str(chunk_path),
            },
            "answer.json": answer.as_dict(),
            "citation-report.json": {
                **answer.citation_report.as_dict(),
                "discarded_citation_rejected": rejected,
                "discarded_chunk_id": discarded_id,
            },
        },
        key_values={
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
            "generation_attempts": attempts,
            "metrics_narratable_as_api": provider not in {"claude-sub", "offline-fake"},
        },
    )


if __name__ == "__main__":
    main()
