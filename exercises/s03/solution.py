"""Implementación de referencia: RRF y deduplicación."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class RankedItem:
    item_id: str
    raw_score: float


@dataclass(frozen=True)
class FusedItem:
    item_id: str
    score: float
    ranks: tuple[int | None, ...]
    raw_scores: tuple[float | None, ...]


def rrf_fuse(
    rankings: Sequence[Sequence[RankedItem]], *, k: int = 60, limit: int = 10
) -> list[FusedItem]:
    """Fusiona canales y conserva sus scores solo como traza."""
    if k <= 0:
        raise ValueError("k debe ser positivo.")
    if limit < 0:
        raise ValueError("limit no puede ser negativo.")
    channel_ranks: list[dict[str, tuple[int, float]]] = []
    first_seen: dict[str, tuple[int, int]] = {}
    for channel_index, ranking in enumerate(rankings):
        positions: dict[str, tuple[int, float]] = {}
        for item_index, item in enumerate(ranking):
            if item.item_id in positions:
                continue
            rank = len(positions) + 1
            positions[item.item_id] = (rank, item.raw_score)
            first_seen.setdefault(item.item_id, (channel_index, item_index))
        channel_ranks.append(positions)

    fused: list[FusedItem] = []
    for item_id in first_seen:
        ranks = tuple(channel.get(item_id, (None, None))[0] for channel in channel_ranks)
        raw_scores = tuple(channel.get(item_id, (None, None))[1] for channel in channel_ranks)
        score = sum(1.0 / (k + rank) for rank in ranks if rank is not None)
        fused.append(FusedItem(item_id, score, ranks, raw_scores))
    fused.sort(key=lambda item: (-item.score, first_seen[item.item_id], item.item_id))
    return fused[:limit]


def rrf_deduplicated(
    rankings: Mapping[str, Sequence[str]], *, k: int = 60, limit: int = 10
) -> list[tuple[str, float]]:
    """Fusiona ranks uno-based sin mezclar scores de los retrievers."""
    if k <= 0 or limit < 0:
        raise ValueError("k debe ser positivo y limit no negativo.")
    scores: dict[str, float] = {}
    first_seen: dict[str, tuple[int, int]] = {}
    for channel_index, ranking in enumerate(rankings.values()):
        unique: set[str] = set()
        rank = 0
        for item_index, item_id in enumerate(ranking):
            if item_id in unique:
                continue
            unique.add(item_id)
            rank += 1
            first_seen.setdefault(item_id, (channel_index, item_index))
            scores[item_id] = scores.get(item_id, 0.0) + 1.0 / (k + rank)
    ordered = sorted(scores, key=lambda item_id: (-scores[item_id], first_seen[item_id], item_id))
    return [(item_id, scores[item_id]) for item_id in ordered[:limit]]
