"""El principal viene de claims confiables, nunca del prompt."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

KNOWN_TENANTS = frozenset({"northstar-health", "pinebridge-care"})
KNOWN_ROLES = frozenset(
    {
        "employee",
        "clinical_ops",
        "compliance",
        "it_admin",
        "facilities",
        "procurement",
        "finance",
        "trainer",
    }
)


@dataclass(frozen=True)
class Principal:
    subject_id: str
    tenant_id: str
    roles: frozenset[str]


def principal_from_trusted_claims(claims: Mapping[str, object]) -> Principal:
    subject = str(claims.get("sub", "")).strip()
    tenant = str(claims.get("tenant_id", "")).strip()
    roles_value = claims.get("roles", ())
    if not subject or tenant not in KNOWN_TENANTS:
        raise ValueError("Identidad incompleta o tenant no permitido.")
    if isinstance(roles_value, str):
        roles: Iterable[str] = (roles_value,)
    elif isinstance(roles_value, Iterable):
        roles = (str(role) for role in roles_value)
    else:
        raise ValueError("Roles inválidos.")
    role_set = frozenset(roles)
    if not role_set or not role_set <= KNOWN_ROLES:
        raise ValueError("Rol desconocido; se falla cerrado.")
    return Principal(subject_id=subject, tenant_id=tenant, roles=role_set)
