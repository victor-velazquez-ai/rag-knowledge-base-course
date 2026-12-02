"""rag-6-2: abstención tipada y conflicto autorizado entre revisiones."""

from __future__ import annotations

import json
import time
from pathlib import Path

from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT
from rag_course.generation.answer import abstain, generate_grounded_answer
from rag_course.generation.context import Passage, build_context
from rag_course.generation.demo_support import emit_capture
from rag_course.providers import choose_provider, create_chat_model, provider_identity
from rag_course.testing import DeterministicChat

LESSON_ID = "rag-6-2"


def _revision_passages() -> tuple[list[Passage], Path]:
    path = ARTIFACTS_ROOT / "captures" / "rag-5-3" / "update-transaction.json"
    if not path.exists():
        raise FileNotFoundError("Ejecuta rag-5-3 antes de capturar rag-6-2.")
    payload = json.loads(path.read_text(encoding="utf-8"))
    revisions = payload.get("revision_evidence", [])
    if len(revisions) < 2:
        raise ValueError("rag-5-3 no guardó las dos revisiones de evidencia.")
    passages = [
        Passage(
            chunk_id=str(item["chunk_id"]),
            document_id=str(item["document_id"]),
            revision=item["revision"],
            page_start=int(item["page_start"]),
            page_end=int(item["page_end"]),
            text=str(item["text"]),
            span_id=str(item["chunk_id"]),
        )
        for item in revisions[:2]
    ]
    return passages, path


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
    for attempt in range(1, 4):
        try:
            result = generate_grounded_answer(
                "What policy rule changed between these authorized revisions?",
                context,
                model,
                expected_status="conflict",
            )
            return result, attempt
        except (ValueError, json.JSONDecodeError) as exc:
            last_error = exc
    raise RuntimeError(f"El conflicto falló tras dos reintentos: {last_error}")


def main() -> None:
    parser = demo_parser(LESSON_ID, accepts_provider=True)
    args = parser.parse_args()
    started = time.perf_counter()
    passages, revision_artifact = _revision_passages()
    context = build_context(passages, token_budget=500)
    if len(context.entries) != 2:
        raise AssertionError("El conflicto autorizado necesita ambas revisiones en contexto.")

    outside = abstain("not_in_documents")
    forbidden = abstain("not_authorized")
    if "NSH-COMP-900" in forbidden.answer:
        raise AssertionError("La abstención autorizada reveló el documento bloqueado.")

    provider = "offline-fake"
    if args.offline:
        model = DeterministicChat((_offline_payload(context),))
    else:
        provider = choose_provider(args.provider)
        model = create_chat_model(provider, max_tokens=512)
    conflict, attempts = _generate_conflict(context, model)
    if not conflict.citation_report.valid:
        raise AssertionError("El conflicto debe citar ambas revisiones.")

    states = {
        "outside_corpus": outside.as_dict(),
        "authorized_conflict": conflict.as_dict(),
        "forbidden": forbidden.as_dict(),
    }
    generator_calls = attempts
    identity = provider_identity(provider) if provider != "offline-fake" else {}
    model_id = conflict.model_id or str(identity.get("model") or "deterministic-fake")
    lines = [
        ("bold", "rag-6-2 · Abstenerse también es responder"),
        ("green", "fuera de corpus -> not_in_documents · generador: 0"),
        ("cyan", f"conflicto autorizado -> conflict · generador: {generator_calls}"),
        ("yellow", "sin permiso -> not_authorized · generador: 0"),
        (None, f"citas del conflicto válidas: {conflict.citation_report.valid}"),
        (None, "título bloqueado revelado: False"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={
            "answer-states.json": states,
            "conflict-context.json": {
                **context.as_dict(),
                "revision_artifact": str(revision_artifact),
            },
        },
        key_values={
            "outside_status": outside.status,
            "conflict_status": conflict.status,
            "forbidden_status": forbidden.status,
            "generator_calls": generator_calls,
            "blocked_title_revealed": False,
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
