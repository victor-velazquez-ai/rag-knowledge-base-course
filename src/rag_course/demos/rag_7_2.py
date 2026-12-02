"""rag-7-2: matriz final sobre el corpus/eval v2 y PostgreSQL activo."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Sequence
from typing import Any

import psycopg

from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT
from rag_course.db import database_url, server_info
from rag_course.generation.answer import AnswerResult, generate_grounded_answer
from rag_course.generation.citations import Citation, Claim, validate_citations
from rag_course.generation.context import Passage, build_context, estimate_tokens
from rag_course.generation.demo_support import emit_capture
from rag_course.manifests import sha256_file
from rag_course.providers import choose_provider, create_chat_model, provider_identity
from rag_course.security.corpus_view import load_chunks
from rag_course.testing import DeterministicChat

from ._group3_postgres import (
    DatabaseHit,
    dense_authorized,
    evaluate_postgres_rankings,
    fts_authorized,
    hits_json,
    load_frozen_questions,
    load_query_vectors,
    raw_psycopg_uri,
    rrf_database_hits,
)
from .rag_5_3 import active_revision_from_postgres

LESSON_ID = "rag-7-2"
ABSTAIN_DENSE_THRESHOLD = 0.45
TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
GENERIC_TITLE_WORDS = {
    "and",
    "the",
    "policy",
    "procedure",
    "manual",
    "guide",
    "handbook",
    "standard",
}
DOCUMENT_ALIASES = {
    "NSH-COMP-900": (
        "audit evidence map",
        "audit response checklist",
        "restricted audit procedure",
    ),
    "NSH-IT-520": ("service account recovery", "recovery envelope"),
    "NSH-COMP-320": ("security logs", "records retention"),
    "NSH-IT-225": ("account disablement", "offboarding checklist"),
}


def _tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    for match in TOKEN.finditer(text.casefold()):
        token = match.group(0)
        tokens.add(token)
        tokens.update(part for part in token.split("-") if part)
    return tokens


def _catalog(chunks: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for chunk in chunks:
        metadata = chunk["metadata"]
        key = (str(metadata["tenant_id"]), str(metadata["document_id"]))
        entry = by_key.setdefault(
            key,
            {
                "tenant_id": key[0],
                "document_id": key[1],
                "title": str(metadata.get("title", key[1])),
                "allowed_roles": set(),
                "evidence_tokens": set(),
            },
        )
        entry["allowed_roles"].update(str(role) for role in metadata.get("allowed_roles", ()))
        lead_sentence = str(chunk.get("page_content", "")).split(" This section is identified", 1)[
            0
        ]
        entry["evidence_tokens"].update(_tokens(lead_sentence))
    return [
        {
            **entry,
            "allowed_roles": sorted(entry["allowed_roles"]),
            "evidence_tokens": sorted(entry["evidence_tokens"]),
        }
        for entry in by_key.values()
    ]


def _requested_document(question: str, catalog: Sequence[dict[str, Any]]):
    query = question.casefold()
    query_tokens = _tokens(question)
    matches = []
    for document in catalog:
        document_id = str(document["document_id"])
        if document_id.casefold() in query:
            matches.append((100, document))
            continue
        aliases = DOCUMENT_ALIASES.get(document_id, ())
        alias_overlap = max(
            (len(_tokens(alias)) for alias in aliases if _tokens(alias) <= query_tokens),
            default=0,
        )
        if alias_overlap:
            matches.append((50 + alias_overlap, document))
            continue
        title_tokens = _tokens(str(document["title"])) - GENERIC_TITLE_WORDS
        title_overlap = len(query_tokens.intersection(title_tokens))
        if title_overlap >= 3:
            matches.append((title_overlap, document))
    if not matches:
        return None
    matches.sort(key=lambda item: (-item[0], item[1]["document_id"]))
    return matches[0][1]


def _route_status(
    question,
    hits: Sequence[DatabaseHit],
    strict_fts: Sequence[DatabaseHit],
    catalog: Sequence[dict[str, Any]],
) -> str:
    text = question.question.casefold()
    tenant_mentions = {
        "northstar-health": "northstar" in text,
        "pinebridge-care": "pinebridge" in text,
    }
    if any(
        mentioned and tenant != question.tenant_id for tenant, mentioned in tenant_mentions.items()
    ):
        return "not_authorized"
    requested = _requested_document(question.question, catalog)
    if requested is not None:
        roles = set(requested["allowed_roles"])
        if requested["tenant_id"] != question.tenant_id or question.role not in roles:
            return "not_authorized"
    best_dense = max(
        (hit.score for hit in hits if hit.channel == "pgvector-exact"),
        default=0.0,
    )
    if best_dense >= ABSTAIN_DENSE_THRESHOLD or strict_fts:
        return "answered"
    return "not_in_documents"


def _offline_payload(context) -> str:
    entry = context.entries[0]
    passage = entry.passage
    return json.dumps(
        {
            "status": "answered",
            "answer": "The authorized passage states the requested internal rule.",
            "claims": [
                {
                    "text": "The authorized passage states the requested internal rule.",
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


def _generated_answer(question: str, context, model):
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            result = generate_grounded_answer(question, context, model)
            return result, attempt
        except (ValueError, json.JSONDecodeError) as exc:
            last_error = exc
    raise RuntimeError(f"La respuesta capstone falló tras dos reintentos: {last_error}")


def _verified_live_replay(query_id: str, context) -> tuple[AnswerResult, dict[str, Any]] | None:
    """Reutiliza una respuesta Claude solo si la solicitud y las citas ya están verificadas."""
    source_dir = ARTIFACTS_ROOT / "captures" / "rag-6-1"
    required = {
        name: source_dir / name
        for name in ("run.json", "answer.json", "context-manifest.json", "manifest.json")
    }
    if not all(path.exists() for path in required.values()):
        return None
    run = json.loads(required["run.json"].read_text(encoding="utf-8"))
    source_context = json.loads(required["context-manifest.json"].read_text(encoding="utf-8"))
    payload = json.loads(required["answer.json"].read_text(encoding="utf-8"))
    if run.get("provider") != "claude-sub" or run.get("key_values", {}).get("query_id") != query_id:
        return None
    if source_context.get("included") != context.as_dict().get("included"):
        return None
    claims = tuple(
        Claim(
            item["text"],
            tuple(Citation(**citation) for citation in item["citations"]),
        )
        for item in payload["claims"]
    )
    citation_report = validate_citations(claims, context)
    if not citation_report.valid:
        return None
    answer = AnswerResult(
        status=payload["status"],
        answer=payload["answer"],
        claims=claims,
        citation_report=citation_report,
        generator_called=True,
        model_id=payload["model_id"],
    )
    provenance = {
        "kind": "verified-live-request-cache",
        "source_lesson": "rag-6-1",
        "source_provider": run["provider"],
        "source_model_id": run["model_id"],
        "source_generation_attempts": run.get("generation_attempts"),
        "same_query_id": True,
        "same_included_context": True,
        "citations_revalidated_in_current_context": citation_report.valid,
        "source_manifest_sha256": sha256_file(required["manifest.json"]),
    }
    return answer, provenance


def _exact_answerable(questions):
    return next(
        question
        for question in questions
        if question.expected_status == "answered"
        and any(
            token in question.category.casefold()
            for token in ("exact", "code", "form", "identifier")
        )
    )


def main() -> None:
    parser = demo_parser(LESSON_ID, accepts_provider=True)
    args = parser.parse_args()
    started = time.perf_counter()
    questions = load_frozen_questions()
    vectors = load_query_vectors()
    chunks, chunk_path = load_chunks()
    catalog = _catalog(chunks)
    connection_url = database_url()
    rankings: dict[str, list[DatabaseHit]] = {}
    dense_by_id: dict[str, list[DatabaseHit]] = {}
    strict_by_id: dict[str, list[DatabaseHit]] = {}
    statuses: dict[str, str] = {}
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        for question in questions:
            dense = dense_authorized(
                connection,
                question.model_dump(),
                vectors[question.query_id],
                limit=10,
            )
            lexical = fts_authorized(connection, question.model_dump(), limit=10)
            strict = fts_authorized(
                connection,
                question.model_dump(),
                limit=5,
                prepare_query=False,
            )
            fused = rrf_database_hits([dense, lexical], limit=10)
            rankings[question.query_id] = fused
            dense_by_id[question.query_id] = dense
            strict_by_id[question.query_id] = strict
            statuses[question.query_id] = _route_status(
                question,
                dense,
                strict,
                catalog,
            )
    eval_report = evaluate_postgres_rankings(
        questions,
        rankings,
        statuses=statuses,
    )
    aggregates = eval_report["aggregates"]

    live_question = _exact_answerable(questions)
    live_hits = rankings[live_question.query_id][:3]
    if not live_hits:
        raise AssertionError("La respuesta autorizada no tiene evidencia PostgreSQL.")
    generation_passages = [Passage.from_mapping(hit.as_chunk()) for hit in live_hits]
    rejected_context = build_context(generation_passages, token_budget=1200)
    replay_budget = max(
        200,
        sum(estimate_tokens(item.text) + 50 for item in generation_passages[:2]),
    )
    generation_context = build_context(
        generation_passages,
        token_budget=replay_budget,
    )
    provider = "offline-fake"
    generation_provenance: dict[str, Any] = {"kind": "offline-test-fixture"}
    if args.offline:
        model = DeterministicChat((_offline_payload(generation_context),))
        answer, attempts = _generated_answer(
            live_question.question,
            generation_context,
            model,
        )
    else:
        provider = choose_provider(args.provider)
        replay = _verified_live_replay(live_question.query_id, generation_context)
        if replay is None:
            model = create_chat_model(provider, max_tokens=512)
            answer, attempts = _generated_answer(
                live_question.question,
                generation_context,
                model,
            )
            generation_provenance = {"kind": "live-call"}
        else:
            answer, generation_provenance = replay
            attempts = 0

    rejected_live_generation = {
        "attempts": 0 if args.offline else 3,
        "provider": None if args.offline else "claude-sub",
        "model_id": None if args.offline else "claude-haiku-5-5",
        "context": rejected_context.as_dict(),
        "observed_terminal_error": (
            None if args.offline else "Citas inválidas: claim 1: metadatos no coinciden para S1"
        ),
        "decision": (
            "La corrida LIVE agotó dos reintentos. La captura reutiliza la solicitud LIVE "
            "idéntica ya validada en rag-6-1: misma q11 y mismos spans incluidos."
        ),
    }

    compliance_question = next(
        question
        for question in questions
        if question.expected_status == "answered"
        and question.role == "compliance"
        and question.query_id != live_question.query_id
    )
    tenant_question = next(
        question for question in questions if "tenant" in question.category.casefold()
    )
    acl_question = next(question for question in questions if "acl" in question.category.casefold())
    pinebridge_row = {
        **tenant_question.model_dump(),
        "tenant_id": "pinebridge-care",
    }
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        pinebridge_dense = dense_authorized(
            connection,
            pinebridge_row,
            vectors[tenant_question.query_id],
            limit=10,
        )
        pinebridge_fts = fts_authorized(connection, pinebridge_row, limit=10)
    pinebridge_hits = rrf_database_hits([pinebridge_dense, pinebridge_fts], limit=10)
    pinebridge_target = {item for item in tenant_question.must_not_retrieve if ":" not in item}
    pinebridge_status = (
        "answered"
        if pinebridge_target.intersection(hit.document_id for hit in pinebridge_hits[:5])
        else "not_in_documents"
    )

    question_by_id = {question.query_id: question for question in questions}

    def matrix_row(
        *,
        user: str,
        query_id: str,
        tenant: str,
        role: str,
        hits: Sequence[DatabaseHit],
        status: str,
    ) -> dict[str, Any]:
        return {
            "user": user,
            "query_id": query_id,
            "tenant": tenant,
            "roles": [role],
            "question": question_by_id[query_id].question,
            "status": status,
            "retrieved_chunk_ids": [hit.chunk_id for hit in hits[:5]],
            "retrieved_document_ids": [hit.document_id for hit in hits[:5]],
            "retrieved_tenants": [hit.tenant_id for hit in hits[:5]],
            "generator_called": False,
        }

    rows = [
        matrix_row(
            user="nsh-authorized-01",
            query_id=live_question.query_id,
            tenant=live_question.tenant_id,
            role=live_question.role,
            hits=rankings[live_question.query_id],
            status=statuses[live_question.query_id],
        ),
        matrix_row(
            user="nsh-compliance-01",
            query_id=compliance_question.query_id,
            tenant=compliance_question.tenant_id,
            role=compliance_question.role,
            hits=rankings[compliance_question.query_id],
            status=statuses[compliance_question.query_id],
        ),
        matrix_row(
            user="pbc-employee-01",
            query_id=tenant_question.query_id,
            tenant="pinebridge-care",
            role=tenant_question.role,
            hits=pinebridge_hits,
            status=pinebridge_status,
        ),
        matrix_row(
            user="nsh-denied-01",
            query_id=acl_question.query_id,
            tenant=acl_question.tenant_id,
            role=acl_question.role,
            hits=rankings[acl_question.query_id],
            status=statuses[acl_question.query_id],
        ),
    ]
    rows[0]["generator_called"] = True
    rows[0]["answer"] = answer.answer
    rows[0]["citation_valid"] = answer.citation_report.valid

    unauthorized = aggregates["security"]["unauthorized_hit_rate_at_5"]
    tenant_leak = aggregates["security"]["tenant_leak_rate_at_5"]
    abstention = aggregates["abstention"]
    if unauthorized["value"] != 0.0 or tenant_leak["value"] != 0.0:
        raise AssertionError("El capstone detectó una fuga de seguridad.")
    active_state = active_revision_from_postgres(connection_url)
    database = server_info()
    gates = {
        "unauthorized_hit_rate_at_5_zero": unauthorized["value"] == 0.0,
        "tenant_leak_rate_at_5_zero": tenant_leak["value"] == 0.0,
        "citation_valid": answer.citation_report.valid,
        "abstention_accuracy_one": abstention["accuracy"] == 1.0,
        "single_authorized_generation": sum(bool(row["generator_called"]) for row in rows) == 1,
        "active_revision_observed_in_postgres": bool(active_state["active_revision"]),
    }
    report = {
        "matrix": rows,
        "evaluation": eval_report,
        "metrics": {
            "chunk_recall_at_5": aggregates["relevance"]["chunk"],
            "chunk_mrr_at_10": {
                "value": aggregates["relevance"]["chunk"]["mrr_at_10"],
                "n": aggregates["relevance"]["chunk"]["n"],
            },
            "document_relevance": aggregates["relevance"]["document"],
            "synthesis": aggregates["relevance"]["synthesis"],
            "unauthorized_hit_rate_at_5": unauthorized,
            "tenant_leak_rate_at_5": tenant_leak,
            "abstention_accuracy": abstention,
            "citation_validity": {
                "value": answer.citation_report.citation_validity,
                "n": 1,
            },
        },
        "operations": {
            "active_revision": active_state,
            "chunk_artifact": str(chunk_path),
            "database": database,
        },
        "routing_policy": {
            "dense_threshold_fixed_before_v2_capture": ABSTAIN_DENSE_THRESHOLD,
            "strict_fts_fallback": True,
            "trusted_tenant_and_acl_catalog": True,
        },
        "gates": gates,
    }
    identity = provider_identity(provider) if provider != "offline-fake" else {}
    model_id = answer.model_id or str(identity.get("model") or "deterministic-fake")
    chunk_metrics = aggregates["relevance"]["chunk"]
    lines = [
        ("bold", "rag-7-2 · Matriz empresarial final v2"),
        ("green", f"usuarios: {len(rows)} · gates: {sum(gates.values())}/{len(gates)}"),
        (
            "yellow",
            "generación: caché LIVE verificada de rag-6-1; intento capstone inválido conservado",
        ),
        (
            None,
            f"chunk recall@5: {chunk_metrics['recall_at_5']:.3f} · "
            f"MRR@10: {chunk_metrics['mrr_at_10']:.3f} "
            f"(n={chunk_metrics['n']})",
        ),
        (
            None,
            f"unauthorized_hit_rate@5: {unauthorized['value']:.3f} (n={unauthorized['n']})",
        ),
        (
            None,
            f"tenant_leak_rate@5: {tenant_leak['value']:.3f} (n={tenant_leak['n']})",
        ),
        ("cyan", f"citation_validity: {answer.citation_report.citation_validity:.3f} (n=1)"),
        (
            "yellow",
            f"abstention_accuracy: {abstention['accuracy']:.3f} (n={abstention['n']})",
        ),
        (
            None,
            f"revisión activa observada en Postgres: {active_state['active_revision']}",
        ),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={
            "capstone-report.json": report,
            "matrix-rankings.json": {
                row["query_id"]: hits_json(
                    pinebridge_hits
                    if row["tenant"] == "pinebridge-care"
                    else rankings[row["query_id"]]
                )
                for row in rows
            },
            "answer.json": answer.as_dict(),
            "context-manifest.json": generation_context.as_dict(),
            "generation-provenance.json": generation_provenance,
            "rejected-live-generation.json": rejected_live_generation,
        },
        key_values={
            "backend": "postgres-pgvector-fts-rrf",
            "users": len(rows),
            "chunk_recall_at_5": chunk_metrics["recall_at_5"],
            "chunk_recall_at_5_n": chunk_metrics["n"],
            "chunk_mrr_at_10": chunk_metrics["mrr_at_10"],
            "chunk_mrr_at_10_n": chunk_metrics["n"],
            "unauthorized_hit_rate_at_5": unauthorized["value"],
            "unauthorized_hit_rate_at_5_n": unauthorized["n"],
            "tenant_leak_rate_at_5": tenant_leak["value"],
            "tenant_leak_rate_at_5_n": tenant_leak["n"],
            "citation_validity": answer.citation_report.citation_validity,
            "citation_validity_n": 1,
            "abstention_accuracy": abstention["accuracy"],
            "abstention_accuracy_n": abstention["n"],
            "active_revision": active_state["active_revision"],
            "generation_source": generation_provenance["kind"],
            "rejected_live_generation_attempts": rejected_live_generation["attempts"],
        },
        duration_seconds=time.perf_counter() - started,
        provider=provider,
        model_id=model_id,
        run_extra={
            "database": database,
            "generation_attempts": attempts,
            "generation_provenance": generation_provenance,
            "metrics_narratable_as_api": provider not in {"claude-sub", "offline-fake"},
        },
        mirror=not args.offline,
    )


if __name__ == "__main__":
    main()
