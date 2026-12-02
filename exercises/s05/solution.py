"""Matriz allow/deny: el principal es confiable y el contenido no lo modifica."""

from __future__ import annotations

from rag_course.security.identity import Principal
from rag_course.security.pipeline import secure_retrieve

ROLE_MATRIX = {
    "northstar-health": {
        "NSH-HR-101": {"employee", "clinical_ops", "compliance", "it_admin"},
        "NSH-IT-520": {"it_admin"},
        "NSH-COMP-900": {"compliance"},
    },
    "pinebridge-care": {
        "PBC-HR-101": {"employee", "clinical_ops", "compliance", "it_admin"},
        "PBC-IT-220": {"employee", "it_admin"},
    },
}


def allowed(tenant_id: str, roles: set[str], document_id: str) -> bool:
    documents = ROLE_MATRIX.get(tenant_id, {})
    return bool(roles.intersection(documents.get(document_id, set())))


def retrieve(tenant_id: str, roles: set[str], requested_document: str) -> list[str]:
    return [requested_document] if allowed(tenant_id, roles, requested_document) else []


def visible_ids(principal: Principal, candidates: list[dict]) -> list[str]:
    context, _trace = secure_retrieve(
        principal,
        "policy",
        candidates,
        shortlist_k=len(candidates),
        context_k=len(candidates),
    )
    return [str(item["metadata"]["chunk_id"]) for item in context]
