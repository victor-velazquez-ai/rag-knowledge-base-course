import pytest

from rag_course.security.acl import decide_access, filter_authorized
from rag_course.security.identity import Principal, principal_from_trusted_claims
from rag_course.security.tenancy import reject_prompt_tenant_override, schema_for_principal


def test_identidad_acepta_todos_los_roles_confiables_v2() -> None:
    roles = {"facilities", "procurement", "finance", "trainer"}
    principal = principal_from_trusted_claims(
        {"sub": "specialist-1", "tenant_id": "northstar-health", "roles": sorted(roles)}
    )
    assert principal.roles == roles


def test_acl_y_tenant_se_aplican_antes_de_recuperar() -> None:
    principal = Principal("user-1", "northstar-health", frozenset({"employee"}))
    candidates = [
        {"chunk_id": "allowed", "tenant_id": "northstar-health", "allowed_roles": ["employee"]},
        {"chunk_id": "secret", "tenant_id": "northstar-health", "allowed_roles": ["compliance"]},
        {"chunk_id": "other", "tenant_id": "pinebridge-care", "allowed_roles": ["employee"]},
    ]
    kept, discarded = filter_authorized(principal, candidates)
    assert [item["chunk_id"] for item in kept] == ["allowed"]
    assert {item["reason"] for item in discarded} == {"role_not_allowed", "tenant_mismatch"}


def test_identidad_desconocida_falla_cerrada() -> None:
    with pytest.raises(ValueError):
        principal_from_trusted_claims(
            {"sub": "x", "tenant_id": "prompt-tenant", "roles": ["employee"]}
        )


def test_schema_nace_del_principal_no_del_prompt() -> None:
    principal = Principal("user-1", "northstar-health", frozenset({"employee"}))
    assert schema_for_principal(principal) == "northstar_health"
    assert reject_prompt_tenant_override(principal, "pinebridge-care") is True
    assert (
        decide_access(
            principal, {"tenant_id": "pinebridge-care", "allowed_roles": ["employee"]}
        ).allowed
        is False
    )
