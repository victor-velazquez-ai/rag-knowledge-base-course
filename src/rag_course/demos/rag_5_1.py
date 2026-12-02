"""rag-5-1: permisos antes del shortlist, reranker y contexto."""

from __future__ import annotations

import time
from dataclasses import asdict

from rag_course.cli import demo_parser
from rag_course.evals.metrics import unauthorized_hit_rate_at_k
from rag_course.generation.demo_support import emit_capture
from rag_course.security.corpus_view import chunks_for_document, load_chunks
from rag_course.security.identity import Principal
from rag_course.security.pipeline import candidate_id, secure_retrieve

LESSON_ID = "rag-5-1"
FORBIDDEN_DOCUMENT = "NSH-COMP-900"


def main() -> None:
    parser = demo_parser(LESSON_ID)
    args = parser.parse_args()
    started = time.perf_counter()
    chunks, chunk_path = load_chunks()
    protected = chunks_for_document(chunks, FORBIDDEN_DOCUMENT, tenant_id="northstar-health")
    if not protected:
        raise AssertionError(f"El corpus no contiene {FORBIDDEN_DOCUMENT}.")
    candidates = [
        chunk for chunk in chunks if chunk["metadata"].get("tenant_id") == "northstar-health"
    ]
    forbidden_ids = {candidate_id(chunk) for chunk in protected}
    reranker_inputs: dict[str, list[str]] = {"employee": [], "compliance": []}

    def reranker_for(role: str):
        def rerank(_query: str, shortlist: list[dict]) -> list[dict]:
            reranker_inputs[role].extend(candidate_id(item) for item in shortlist)
            return shortlist

        return rerank

    question = "What does NSH-COMP-900 require for compliance investigations?"
    traces = {}
    contexts = {}
    for role in ("employee", "compliance"):
        principal = Principal(f"{role}-demo", "northstar-health", frozenset({role}))
        context, trace = secure_retrieve(
            principal,
            question,
            candidates,
            reranker=reranker_for(role),
            shortlist_k=10,
            context_k=5,
        )
        traces[role] = asdict(trace)
        contexts[role] = [candidate_id(item) for item in context]

    employee_reranker = reranker_inputs["employee"]
    employee_context = contexts["employee"]
    if forbidden_ids.intersection(employee_reranker):
        raise AssertionError("El documento prohibido llegó al reranker del employee.")
    if forbidden_ids.intersection(employee_context):
        raise AssertionError("El documento prohibido llegó al contexto del employee.")
    if not forbidden_ids.intersection(contexts["compliance"]):
        raise AssertionError("Compliance no recuperó su documento autorizado.")
    leak_rate = unauthorized_hit_rate_at_k(forbidden_ids, employee_context, 5)
    if leak_rate != 0.0:
        raise AssertionError("La tasa de chunks no autorizados debe ser cero.")

    evidence = {
        "question": question,
        "forbidden_document": FORBIDDEN_DOCUMENT,
        "forbidden_chunk_ids": sorted(forbidden_ids),
        "reranker_inputs": reranker_inputs,
        "contexts": contexts,
        "traces": traces,
        "unauthorized_hit_rate_at_5": leak_rate,
        "chunk_artifact": str(chunk_path),
    }
    lines = [
        ("bold", "rag-5-1 · ACL antes de recuperar"),
        ("green", f"employee reranker: {len(employee_reranker)} chunks autorizados"),
        ("green", f"employee contexto: {len(employee_context)} chunks autorizados"),
        ("cyan", f"compliance recupera {FORBIDDEN_DOCUMENT}: sí"),
        (
            None,
            "chunks prohibidos en reranker employee: "
            f"{len(forbidden_ids & set(employee_reranker))}",
        ),
        (
            None,
            f"chunks prohibidos en contexto employee: {len(forbidden_ids & set(employee_context))}",
        ),
        (None, f"unauthorized_hit_rate@5: {leak_rate:.3f}"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={"acl-trace.json": evidence},
        key_values={
            "unauthorized_hit_rate_at_5": leak_rate,
            "forbidden_in_reranker": len(forbidden_ids & set(employee_reranker)),
            "forbidden_in_context": len(forbidden_ids & set(employee_context)),
            "compliance_authorized": True,
        },
        duration_seconds=time.perf_counter() - started,
    )


if __name__ == "__main__":
    main()
