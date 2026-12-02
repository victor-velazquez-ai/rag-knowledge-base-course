"""rag-6-2: abstención tipada y conflicto autorizado desde PostgreSQL."""

from __future__ import annotations

import json
import time
from pathlib import Path

import psycopg

from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT
from rag_course.db import database_url, server_info
from rag_course.evals.metrics import span_coverage_at_k
from rag_course.generation.answer import abstain, generate_grounded_answer
from rag_course.generation.context import Passage, build_context
from rag_course.generation.demo_support import capture_guard, emit_capture
from rag_course.providers import choose_provider, create_chat_model, provider_identity
from rag_course.testing import DeterministicChat

from ._group3_postgres import raw_psycopg_uri
from .rag_5_3 import CHUNK_TABLE, load_update_inputs

LESSON_ID = "rag-6-2"


def _revision_passages(connection_url: str) -> tuple[list[Passage], dict, Path]:
    inputs = load_update_inputs()
    evidence = list(inputs.revision_evidence)
    wanted = [str(item["chunk_id"]) for item in evidence]
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        rows = connection.execute(
            f"""
            SELECT chunk_id, content, metadata, state
            FROM {inputs.schema}.{CHUNK_TABLE}
            WHERE document_id = %s AND chunk_id = ANY(%s)
            ORDER BY chunk_id
            """,
            (inputs.document_id, wanted),
        ).fetchall()
    by_id = {
        str(chunk_id): {
            "content": str(content),
            "metadata": dict(metadata),
            "state": str(state),
        }
        for chunk_id, content, metadata, state in rows
    }
    if set(by_id) != set(wanted):
        raise AssertionError("rag-5-3 no dejó las dos revisiones comparables en Postgres.")
    passages = []
    states = {}
    for item in evidence:
        chunk_id = str(item["chunk_id"])
        row = by_id[chunk_id]
        metadata = row["metadata"]
        states[str(metadata["revision"])] = row["state"]
        passages.append(
            Passage(
                chunk_id=chunk_id,
                document_id=str(metadata["document_id"]),
                revision=str(metadata["revision"]),
                page_start=int(metadata["page_start"]),
                page_end=int(metadata["page_end"]),
                text=row["content"],
                span_id=chunk_id,
            )
        )
    if set(states.values()) != {"active", "retired"}:
        raise AssertionError(f"Estados de revisión inesperados: {states}")
    artifact = ARTIFACTS_ROOT / "captures" / "rag-5-3" / "update-transaction.json"
    return passages, {"states": states, "rows": by_id}, artifact


def _offline_payload(context) -> str:
    citations = []
    for entry in context.entries:
        passage = entry.passage
        citations.append(
            {
                "ref": entry.ref,
                "document_id": passage.document_id,
                "revision": passage.revision,
                "page": passage.page_start,
                "span_id": entry.span_id,
            }
        )
    return json.dumps(
        {
            "status": "conflict",
            "answer": "The two authorized revisions state different requirements.",
            "claims": [
                {
                    "text": "The authorized revisions conflict.",
                    "citations": citations,
                }
            ],
        }
    )


def _generate_conflict(context, model):
    last_error: Exception | None = None
    rejected = []
    for attempt in range(1, 4):
        try:
            result = generate_grounded_answer(
                "What policy rule changed between these authorized revisions?",
                context,
                model,
                expected_status="conflict",
            )
            return result, attempt, rejected
        except (ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            rejected.append(
                {
                    "attempt": attempt,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "citation_validation_failure": str(exc).startswith("Citas inválidas:"),
                }
            )
    raise RuntimeError(f"El conflicto falló tras dos reintentos: {last_error}")


@capture_guard
def main() -> None:
    parser = demo_parser(LESSON_ID, accepts_provider=True)
    args = parser.parse_args()
    started = time.perf_counter()
    connection_url = database_url()
    passages, postgres_evidence, revision_artifact = _revision_passages(connection_url)
    context = build_context(passages, token_budget=800)
    if len(context.entries) != 2:
        raise AssertionError("El conflicto autorizado necesita ambas revisiones en contexto.")

    outside = abstain("not_in_documents")
    forbidden = abstain("not_authorized")
    if any(passage.document_id in forbidden.answer for passage in passages):
        raise AssertionError("La abstención autorizada reveló el documento bloqueado.")

    provider = "offline-fake"
    if args.offline:
        model = DeterministicChat((_offline_payload(context),))
    else:
        provider = choose_provider(args.provider)
        model = create_chat_model(provider, max_tokens=512)
    conflict, attempts, rejected_attempts = _generate_conflict(context, model)
    if not conflict.citation_report.valid:
        raise AssertionError("El conflicto debe citar ambas revisiones.")

    required_ids = {passage.chunk_id for passage in passages}
    included_ids = list(context.included_chunk_ids)
    coverage = span_coverage_at_k(required_ids, included_ids, 5)
    if coverage != 1.0:
        raise AssertionError("El contexto del conflicto no cubre las dos revisiones.")
    states = {
        "outside_corpus": outside.as_dict(),
        "authorized_conflict": conflict.as_dict(),
        "forbidden": forbidden.as_dict(),
    }
    database = server_info()
    identity = provider_identity(provider) if provider != "offline-fake" else {}
    model_id = conflict.model_id or str(identity.get("model") or "deterministic-fake")
    lines = [
        ("bold", "rag-6-2 · Abstenerse también es responder"),
        ("cyan", "evidencia del conflicto: PostgreSQL active + retired"),
        ("green", "fuera de corpus -> not_in_documents · generador: 0"),
        ("cyan", f"conflicto autorizado -> conflict · generador: {attempts}"),
        ("yellow", "sin permiso -> not_authorized · generador: 0"),
        (None, f"citas del conflicto válidas: {conflict.citation_report.valid}"),
        (None, f"chunk span coverage@5: {coverage:.3f} (n=1)"),
        (None, "título bloqueado revelado: False"),
        (None, f"intentos rechazados conservados: {len(rejected_attempts)}"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={
            "answer-states.json": states,
            "conflict-context.json": {
                **context.as_dict(),
                "backend": "postgres",
                "postgres_evidence": postgres_evidence,
                "revision_artifact": str(revision_artifact),
                "metrics": {"chunk_span_coverage_at_5": {"value": coverage, "n": 1}},
            },
            "rejected-generation-attempts.json": rejected_attempts,
        },
        key_values={
            "backend": "postgres",
            "outside_status": outside.status,
            "conflict_status": conflict.status,
            "forbidden_status": forbidden.status,
            "generator_calls": attempts,
            "chunk_span_coverage_at_5": coverage,
            "chunk_span_coverage_at_5_n": 1,
            "blocked_title_revealed": False,
            "rejected_generation_attempts": len(rejected_attempts),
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
