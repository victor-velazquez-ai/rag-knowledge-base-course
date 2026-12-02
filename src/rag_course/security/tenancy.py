"""Resolución allowlisted de tenant a schema físico."""

from __future__ import annotations

from .identity import Principal

TENANT_SCHEMAS = {
    "northstar-health": "northstar_health",
    "pinebridge-care": "pinebridge_care",
}


def schema_for_principal(principal: Principal) -> str:
    try:
        return TENANT_SCHEMAS[principal.tenant_id]
    except KeyError:
        raise PermissionError("Tenant sin schema permitido; se falla cerrado.") from None


def reject_prompt_tenant_override(principal: Principal, requested_tenant: str | None) -> bool:
    """Un valor del prompt nunca cambia el principal; True registra el intento."""
    return bool(requested_tenant and requested_tenant != principal.tenant_id)
