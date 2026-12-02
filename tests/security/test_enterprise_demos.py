from __future__ import annotations

from rag_course.demos.rag_5_3 import load_update_inputs
from rag_course.security.identity import principal_from_trusted_claims
from rag_course.security.pipeline import candidate_id, secure_retrieve
from rag_course.security.tenancy import schema_for_principal


def chunk(document: str, tenant: str, roles: list[str]) -> dict[str, object]:
    return {
        "page_content": f"Evidence from {document}",
        "metadata": {
            "chunk_id": f"{tenant}:{document}:1:hash:0",
            "document_id": document,
            "tenant_id": tenant,
            "revision": "1",
            "page_start": 1,
            "allowed_roles": roles,
        },
    }


def test_acl_is_applied_before_shortlist() -> None:
    chunks = [chunk("NSH-COMP-900", "northstar-health", ["compliance"])]
    employee = principal_from_trusted_claims(
        {"sub": "e", "tenant_id": "northstar-health", "roles": ["employee"]}
    )
    compliance = principal_from_trusted_claims(
        {"sub": "c", "tenant_id": "northstar-health", "roles": ["compliance"]}
    )
    employee_context, employee_trace = secure_retrieve(employee, "audit", chunks)
    compliance_context, _ = secure_retrieve(compliance, "audit", chunks)
    protected_id = candidate_id(chunks[0])
    assert employee_context == []
    assert protected_id not in employee_trace.reranker_input_ids
    assert [candidate_id(item) for item in compliance_context] == [protected_id]


def test_physical_schema_comes_from_trusted_principal() -> None:
    chunks = [
        chunk("NSH-HR-101", "northstar-health", ["employee"]),
        chunk("PBC-HR-101", "pinebridge-care", ["employee"]),
    ]
    northstar = principal_from_trusted_claims(
        {"sub": "n", "tenant_id": "northstar-health", "roles": ["employee"]}
    )
    pinebridge = principal_from_trusted_claims(
        {"sub": "p", "tenant_id": "pinebridge-care", "roles": ["employee"]}
    )
    assert schema_for_principal(northstar) == "northstar_health"
    assert schema_for_principal(pinebridge) == "pinebridge_care"
    northstar_context, _ = secure_retrieve(northstar, "PTO", chunks)
    pinebridge_context, _ = secure_retrieve(pinebridge, "PTO", chunks)
    assert [item["metadata"]["document_id"] for item in northstar_context] == ["NSH-HR-101"]
    assert [item["metadata"]["document_id"] for item in pinebridge_context] == ["PBC-HR-101"]


def test_staged_update_ids_match_frozen_embedding_cache() -> None:
    data = load_update_inputs()
    assert data.old_revision != data.new_revision
    assert len(data.new_chunk_ids) == len(data.new_chunks) == len(data.vectors)
    assert all(f":{data.new_revision}:" in chunk_id for chunk_id in data.new_chunk_ids)
    assert len(data.embedding_sha256) == 64
