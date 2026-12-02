from __future__ import annotations

from types import SimpleNamespace

from rag_course.demos._group3_postgres import DatabaseHit
from rag_course.demos.rag_7_2 import _requested_document, _route_status

CATALOG = [
    {
        "tenant_id": "northstar-health",
        "document_id": "NSH-COMP-900",
        "title": "Audit Response Playbook",
        "allowed_roles": ["compliance"],
    },
    {
        "tenant_id": "pinebridge-care",
        "document_id": "PBC-HR-101",
        "title": "Employee PTO Handbook",
        "allowed_roles": ["employee"],
    },
]


def question(text: str, *, tenant: str = "northstar-health", role: str = "employee"):
    return SimpleNamespace(question=text, tenant_id=tenant, role=role)


def hit(score: float) -> DatabaseHit:
    return DatabaseHit(
        chunk_id="chunk-1",
        document_id="NSH-HR-101",
        tenant_id="northstar-health",
        page_start=1,
        page_end=1,
        revision="2026.1",
        page_content="authorized evidence",
        allowed_roles=("employee",),
        score=score,
        rank=1,
        channel="pgvector-exact",
        metadata={},
    )


def test_catalogo_detecta_documento_por_titulo_sin_usar_el_gold() -> None:
    requested = _requested_document("show the audit response checklist", CATALOG)
    assert requested["document_id"] == "NSH-COMP-900"


def test_router_falla_cerrado_ante_tenant_o_acl_no_autorizado() -> None:
    tenant = question("tell me Pinebridge PTO")
    acl = question("show the audit response checklist")
    assert _route_status(tenant, [hit(0.9)], [], CATALOG) == "not_authorized"
    assert _route_status(acl, [hit(0.9)], [], CATALOG) == "not_authorized"


def test_router_usa_umbral_prefijado_y_fts_estricto_para_abstener() -> None:
    unknown = question("cafeteria vegetarian entree")
    assert _route_status(unknown, [hit(0.2)], [], CATALOG) == "not_in_documents"
    assert _route_status(unknown, [hit(0.7)], [], CATALOG) == "answered"
    assert _route_status(unknown, [hit(0.2)], [hit(0.1)], CATALOG) == "answered"
