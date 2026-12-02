"""Autorización determinista aplicada antes del candidate pool."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .identity import Principal


@dataclass(frozen=True)
class AccessDecision:
    allowed: bool
    reason: str


def decide_access(principal: Principal, metadata: Mapping[str, Any]) -> AccessDecision:
    if metadata.get("tenant_id") != principal.tenant_id:
        return AccessDecision(False, "tenant_mismatch")
    allowed_roles = frozenset(str(role) for role in metadata.get("allowed_roles", ()))
    if not allowed_roles.intersection(principal.roles):
        return AccessDecision(False, "role_not_allowed")
    return AccessDecision(True, "allowed")


def filter_authorized(
    principal: Principal, candidates: Iterable[Mapping[str, Any]]
) -> tuple[list[Mapping[str, Any]], list[dict[str, str]]]:
    kept: list[Mapping[str, Any]] = []
    discarded: list[dict[str, str]] = []
    for candidate in candidates:
        metadata = candidate.get("metadata", candidate)
        decision = decide_access(principal, metadata)
        if decision.allowed:
            kept.append(candidate)
        else:
            discarded.append(
                {"chunk_id": str(metadata.get("chunk_id", "unknown")), "reason": decision.reason}
            )
    return kept, discarded
