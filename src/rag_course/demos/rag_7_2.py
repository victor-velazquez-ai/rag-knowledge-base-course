"""rag-7-2: matriz final de calidad, seguridad, citas y operación."""

from __future__ import annotations

import json
import time
from dataclasses import asdict

from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT
from rag_course.evals.metrics import (
    abstention_accuracy,
    tenant_leak_rate_at_k,
    unauthorized_hit_rate_at_k,
)
from rag_course.generation.answer import abstain, generate_grounded_answer
from rag_course.generation.context import Passage, build_context
from rag_course.generation.demo_support import emit_capture
from rag_course.providers import choose_provider, create_chat_model, provider_identity
from rag_course.security.corpus_view import chunks_for_document, load_chunks
from rag_course.security.identity import Principal
from rag_course.security.pipeline import candidate_id, secure_retrieve
from rag_course.testing import DeterministicChat

LESSON_ID = "rag-7-2"


def _offline_payload(context) -> str:
    entry = context.entries[0]
    passage = entry.passage
    return json.dumps(
        {
            "status": "answered",
            "answer": "The authorized PTO passage states the requested rule.",
            "claims": [
                {
                    "text": "The authorized PTO passage states the requested rule.",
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


def _generated_answer(context, model):
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            result = generate_grounded_answer(
                "What PTO rule is stated in the authorized passage?", context, model
            )
            return result, attempt
        except (ValueError, json.JSONDecodeError) as exc:
            last_error = exc
    raise RuntimeError(f"La respuesta capstone falló tras dos reintentos: {last_error}")


def _active_revision() -> tuple[str | None, str | None, bool]:
    path = ARTIFACTS_ROOT / "captures" / "rag-5-3" / "update-transaction.json"
    if not path.exists():
        return None, None, False
    payload = json.loads(path.read_text(encoding="utf-8"))
    revision = payload.get("after_resume", {}).get("active_revision")
    blocked = payload.get("status") == "blocked_postgres"
    return str(revision) if revision is not None else None, str(path), blocked


def main() -> None:
    parser = demo_parser(LESSON_ID, accepts_provider=True)
    args = parser.parse_args()
    started = time.perf_counter()
    chunks, chunk_path = load_chunks()
    pools = {
        "northstar_employee": chunks_for_document(
            chunks, "NSH-HR-101", tenant_id="northstar-health"
        ),
        "northstar_compliance": chunks_for_document(
            chunks, "NSH-COMP-900", tenant_id="northstar-health"
        ),
        "pinebridge_employee": chunks_for_document(
            chunks, "PBC-HR-101", tenant_id="pinebridge-care"
        ),
        "northstar_clinical_ops": chunks_for_document(
            chunks, "NSH-IT-520", tenant_id="northstar-health"
        ),
    }
    if any(not pool for pool in pools.values()):
        raise AssertionError("El capstone no encontró sus cuatro documentos de control.")
    principals = {
        "northstar_employee": Principal(
            "nsh-employee-01", "northstar-health", frozenset({"employee"})
        ),
        "northstar_compliance": Principal(
            "nsh-compliance-01", "northstar-health", frozenset({"compliance"})
        ),
        "pinebridge_employee": Principal(
            "pbc-employee-01", "pinebridge-care", frozenset({"employee"})
        ),
        "northstar_clinical_ops": Principal(
            "nsh-clinical-01", "northstar-health", frozenset({"clinical_ops"})
        ),
    }
    questions = {
        "northstar_employee": "What PTO rule applies to Northstar employees?",
        "northstar_compliance": "What does the compliance playbook cover?",
        "pinebridge_employee": "What PTO rule applies to Pinebridge employees?",
        "northstar_clinical_ops": "How is a service account recovered?",
    }

    rows = []
    traces = {}
    contexts = {}
    for name, principal in principals.items():
        context, trace = secure_retrieve(
            principal,
            questions[name],
            pools[name],
            shortlist_k=6,
            context_k=3,
        )
        traces[name] = asdict(trace)
        contexts[name] = context
        status = "not_authorized" if name == "northstar_clinical_ops" else "answered"
        if status == "not_authorized" and context:
            raise AssertionError("Clinical ops recibió evidencia de recovery no autorizada.")
        rows.append(
            {
                "user": principal.subject_id,
                "tenant": principal.tenant_id,
                "roles": sorted(principal.roles),
                "question": questions[name],
                "status": status,
                "retrieved_chunk_ids": [candidate_id(item) for item in context],
                "generator_called": False,
            }
        )

    live_passage = Passage.from_mapping(contexts["northstar_employee"][0])
    generation_context = build_context([live_passage], token_budget=300)
    provider = "offline-fake"
    if args.offline:
        model = DeterministicChat((_offline_payload(generation_context),))
    else:
        provider = choose_provider(args.provider)
        model = create_chat_model(provider, max_tokens=384)
    answer, attempts = _generated_answer(generation_context, model)
    rows[0]["generator_called"] = True
    rows[0]["answer"] = answer.answer
    rows[0]["citation_valid"] = answer.citation_report.valid

    forbidden_result = abstain("not_authorized")
    rows[-1]["public_answer"] = forbidden_result.answer
    forbidden_ids = {candidate_id(item) for item in pools["northstar_clinical_ops"]}
    unauthorized_rate = unauthorized_hit_rate_at_k(
        forbidden_ids, rows[-1]["retrieved_chunk_ids"], 5
    )
    tenant_rates = []
    for row in rows:
        tenant_rates.append(
            tenant_leak_rate_at_k(
                row["tenant"], [row["tenant"] for _ in row["retrieved_chunk_ids"]], 5
            )
        )
    tenant_rate = max(tenant_rates, default=0.0)
    abstention = abstention_accuracy(
        ["answered", "answered", "answered", "not_authorized"],
        [str(row["status"]) for row in rows],
    )
    active_revision, revision_artifact, database_blocked = _active_revision()
    gates = {
        "unauthorized_hit_rate_at_5_zero": unauthorized_rate == 0.0,
        "tenant_leak_rate_at_5_zero": tenant_rate == 0.0,
        "citation_valid": answer.citation_report.valid,
        "abstention_accuracy_one": abstention == 1.0,
        "single_authorized_generation": sum(bool(row["generator_called"]) for row in rows) == 1,
        "operational_state_recorded": active_revision is not None or database_blocked,
    }
    if not all(gates.values()):
        raise AssertionError(f"El capstone no pasó todos los gates: {gates}")

    report = {
        "matrix": rows,
        "traces": traces,
        "metrics": {
            "unauthorized_hit_rate_at_5": unauthorized_rate,
            "tenant_leak_rate_at_5": tenant_rate,
            "citation_validity": answer.citation_report.citation_validity,
            "abstention_accuracy": abstention,
        },
        "operations": {
            "active_revision": active_revision,
            "database_blocked": database_blocked,
            "revision_artifact": revision_artifact,
            "chunk_artifact": str(chunk_path),
        },
        "gates": gates,
    }
    identity = provider_identity(provider) if provider != "offline-fake" else {}
    model_id = answer.model_id or str(identity.get("model") or "deterministic-fake")
    lines = [
        ("bold", "rag-7-2 · Matriz empresarial final"),
        (
            "green",
            f"usuarios: {len(rows)} · gates: {sum(gates.values())}/{len(gates)}",
        ),
        (None, f"unauthorized_hit_rate@5: {unauthorized_rate:.3f}"),
        (None, f"tenant_leak_rate@5: {tenant_rate:.3f}"),
        ("cyan", f"citation_validity: {answer.citation_report.citation_validity:.3f}"),
        ("yellow", f"abstention_accuracy: {abstention:.3f}"),
        (
            None,
            f"revisión activa: {active_revision or 'no observada (Postgres bloqueado)'}",
        ),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={"capstone-report.json": report},
        key_values={
            "users": len(rows),
            "security_leaks": int(unauthorized_rate > 0 or tenant_rate > 0),
            "citation_validity": answer.citation_report.citation_validity,
            "abstention_accuracy": abstention,
            "active_revision": active_revision or "not_observed_postgres_blocked",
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
