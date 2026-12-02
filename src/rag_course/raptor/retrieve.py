"""Retrieval sobre hojas, collapsed tree y traversal acotado."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .build import RaptorNode, SourcePage, validate_tree


@dataclass(frozen=True)
class TreeHit:
    node_id: str
    level: int
    score: float
    source_chunk_ids: tuple[str, ...]
    source_pages: tuple[SourcePage, ...]
    token_count: int


@dataclass(frozen=True)
class TreeRetrieval:
    strategy: str
    hits: tuple[TreeHit, ...]
    visited_node_ids: tuple[str, ...]
    context_tokens: int

    @property
    def visited_nodes(self) -> int:
        return len(self.visited_node_ids)


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right) or not left:
        raise ValueError("Los vectores deben tener la misma dimensión no vacía.")
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        raise ValueError("Cosine similarity no acepta vectores cero.")
    return numerator / (left_norm * right_norm)


def _rank(query_embedding: Sequence[float], nodes: Sequence[RaptorNode]) -> list[TreeHit]:
    hits = [
        TreeHit(
            node_id=node.node_id,
            level=node.level,
            score=cosine_similarity(query_embedding, node.embedding),
            source_chunk_ids=tuple(node.source_chunk_ids),
            source_pages=tuple(node.source_pages),
            token_count=node.token_count,
        )
        for node in nodes
    ]
    return sorted(hits, key=lambda hit: (-hit.score, -hit.level, hit.node_id))


def leaf_search(
    query_embedding: Sequence[float], nodes: Sequence[RaptorNode], *, top_k: int = 5
) -> TreeRetrieval:
    leaves = [node for node in nodes if node.is_leaf]
    hits = tuple(_rank(query_embedding, leaves)[:top_k])
    return TreeRetrieval(
        strategy="leaves",
        hits=hits,
        visited_node_ids=tuple(node.node_id for node in leaves),
        context_tokens=sum(hit.token_count for hit in hits),
    )


def collapsed_tree_search(
    query_embedding: Sequence[float], nodes: Sequence[RaptorNode], *, top_k: int = 5
) -> TreeRetrieval:
    hits = tuple(_rank(query_embedding, nodes)[:top_k])
    return TreeRetrieval(
        strategy="collapsed_tree",
        hits=hits,
        visited_node_ids=tuple(node.node_id for node in nodes),
        context_tokens=sum(hit.token_count for hit in hits),
    )


def traversal_search(
    query_embedding: Sequence[float],
    nodes: Sequence[RaptorNode],
    *,
    top_k: int = 5,
    beam_width: int = 2,
    max_visited: int = 12,
) -> TreeRetrieval:
    """Desciende por los hijos más relevantes bajo un presupuesto de nodos."""
    validation = validate_tree(nodes)
    if beam_width < 1 or max_visited < 1:
        raise ValueError("beam_width y max_visited deben ser positivos.")
    by_id = {node.node_id: node for node in nodes}
    root = by_id[validation.root_id]
    frontier: list[tuple[float, str]] = [
        (cosine_similarity(query_embedding, root.embedding), root.node_id)
    ]
    visited: list[str] = []
    reached: list[RaptorNode] = []
    while frontier and len(visited) < max_visited:
        frontier.sort(key=lambda item: (-item[0], item[1]))
        _, node_id = frontier.pop(0)
        if node_id in visited:
            continue
        node = by_id[node_id]
        visited.append(node_id)
        reached.append(node)
        if node.is_leaf:
            continue
        children = [by_id[child_id] for child_id in node.child_ids]
        child_scores = [
            (cosine_similarity(query_embedding, child.embedding), child.node_id)
            for child in children
        ]
        child_scores.sort(key=lambda item: (-item[0], item[1]))
        frontier.extend(child_scores[:beam_width])

    ranked = _rank(query_embedding, reached)
    hits = tuple(ranked[:top_k])
    return TreeRetrieval(
        strategy="traversal",
        hits=hits,
        visited_node_ids=tuple(visited),
        context_tokens=sum(hit.token_count for hit in hits),
    )
