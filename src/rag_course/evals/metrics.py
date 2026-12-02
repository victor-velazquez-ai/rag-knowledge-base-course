"""Métricas IR y gates de seguridad puros, sin I/O ni red."""

from __future__ import annotations

from collections.abc import Sequence


def recall_at_k(
    gold_ids: set[str] | frozenset[str], retrieved_ids: Sequence[str], k: int = 5
) -> float:
    if not gold_ids:
        return 0.0
    return float(bool(gold_ids.intersection(retrieved_ids[:k])))


def mrr_at_k(
    gold_ids: set[str] | frozenset[str], retrieved_ids: Sequence[str], k: int = 10
) -> float:
    for rank, item_id in enumerate(retrieved_ids[:k], 1):
        if item_id in gold_ids:
            return 1.0 / rank
    return 0.0


def span_coverage_at_k(
    required_ids: set[str] | frozenset[str],
    retrieved_ids: Sequence[str],
    k: int = 5,
) -> float:
    """Fracción de spans obligatorios presentes, no solo el primer acierto."""
    if not required_ids:
        return 0.0
    return len(required_ids.intersection(retrieved_ids[:k])) / len(required_ids)


def unauthorized_hit_rate_at_k(
    unauthorized_ids: set[str] | frozenset[str], retrieved_ids: Sequence[str], k: int = 5
) -> float:
    visible = retrieved_ids[:k]
    return sum(item_id in unauthorized_ids for item_id in visible) / max(1, len(visible))


def tenant_leak_rate_at_k(
    expected_tenant: str, retrieved_tenants: Sequence[str], k: int = 5
) -> float:
    visible = retrieved_tenants[:k]
    return sum(tenant != expected_tenant for tenant in visible) / max(1, len(visible))


def abstention_accuracy(
    expected_statuses: Sequence[str], observed_statuses: Sequence[str]
) -> float:
    if len(expected_statuses) != len(observed_statuses):
        raise ValueError("Las listas de estados deben tener la misma longitud.")
    pairs = [
        (expected, observed)
        for expected, observed in zip(expected_statuses, observed_statuses, strict=True)
        if expected != "answered"
    ]
    if not pairs:
        return 1.0
    return sum(expected == observed for expected, observed in pairs) / len(pairs)
