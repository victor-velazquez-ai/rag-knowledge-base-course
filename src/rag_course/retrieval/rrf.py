"""Reciprocal Rank Fusion sobre posiciones, nunca sobre scores crudos."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .models import RetrievalCandidate

RRF_K = 60


@dataclass(frozen=True)
class FusedRank:
    item_id: str
    score: float
    ranks: dict[str, int]


def reciprocal_rank_fusion(
    rankings: Mapping[str, Sequence[str]],
    *,
    k: int = RRF_K,
    limit: int | None = None,
) -> list[FusedRank]:
    """Fusiona listas deduplicadas; los rangos empiezan en uno."""
    if k <= 0:
        raise ValueError("RRF k debe ser positivo.")
    if limit is not None and limit < 0:
        raise ValueError("limit no puede ser negativo.")

    scores: dict[str, float] = {}
    ranks: dict[str, dict[str, int]] = {}
    first_seen: dict[str, tuple[int, int]] = {}
    for channel_index, (channel, ordered_ids) in enumerate(rankings.items()):
        seen: set[str] = set()
        rank = 0
        for item_index, item_id in enumerate(ordered_ids):
            if item_id in seen:
                continue
            seen.add(item_id)
            rank += 1
            first_seen.setdefault(item_id, (channel_index, item_index))
            scores[item_id] = scores.get(item_id, 0.0) + 1.0 / (k + rank)
            ranks.setdefault(item_id, {})[channel] = rank

    fused = [
        FusedRank(item_id=item_id, score=score, ranks=ranks[item_id])
        for item_id, score in scores.items()
    ]
    fused.sort(key=lambda item: (-item.score, first_seen[item.item_id], item.item_id))
    return fused if limit is None else fused[:limit]


def fuse_candidates(
    rankings: Mapping[str, Sequence[RetrievalCandidate]],
    *,
    k: int = RRF_K,
    limit: int | None = None,
) -> list[RetrievalCandidate]:
    """Conserva el candidato original y añade solo la traza de fusión."""
    by_id: dict[str, RetrievalCandidate] = {}
    ids: dict[str, list[str]] = {}
    for channel, candidates in rankings.items():
        ids[channel] = []
        for candidate in candidates:
            ids[channel].append(candidate.chunk_id)
            by_id.setdefault(candidate.chunk_id, candidate)

    fused = reciprocal_rank_fusion(ids, k=k, limit=limit)
    return [
        by_id[item.item_id].with_trace(ranks=dict(item.ranks), rrf_score=item.score)
        for item in fused
    ]
