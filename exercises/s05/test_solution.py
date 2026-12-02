from rag_course.evals.metrics import (
    tenant_leak_rate_at_k,
    unauthorized_hit_rate_at_k,
)
from rag_course.security.identity import Principal

from .solution import visible_ids

CANDIDATES = [
    {
        "page_content": "policy",
        "metadata": {
            "chunk_id": "n-employee",
            "document_id": "n",
            "tenant_id": "northstar-health",
            "allowed_roles": ["employee"],
        },
    },
    {
        "page_content": "policy",
        "metadata": {
            "chunk_id": "n-compliance",
            "document_id": "n-secret",
            "tenant_id": "northstar-health",
            "allowed_roles": ["compliance"],
        },
    },
    {
        "page_content": "policy",
        "metadata": {
            "chunk_id": "p-employee",
            "document_id": "p",
            "tenant_id": "pinebridge-care",
            "allowed_roles": ["employee"],
        },
    },
]


def test_matriz_allow_deny_y_gates_en_cero() -> None:
    northstar = Principal("n", "northstar-health", frozenset({"employee"}))
    pinebridge = Principal("p", "pinebridge-care", frozenset({"employee"}))

    northstar_ids = visible_ids(northstar, CANDIDATES)
    pinebridge_ids = visible_ids(pinebridge, CANDIDATES)

    assert northstar_ids == ["n-employee"]
    assert pinebridge_ids == ["p-employee"]
    assert unauthorized_hit_rate_at_k({"n-compliance"}, northstar_ids) == 0.0
    assert tenant_leak_rate_at_k("northstar-health", ["northstar-health"]) == 0.0
