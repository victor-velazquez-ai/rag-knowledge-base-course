"""Implementación de referencia: validar y recuperar de un árbol."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from rag_course.raptor.build import RaptorNode, TreeValidation
from rag_course.raptor.build import validate_tree as _validate_tree
from rag_course.raptor.retrieve import TreeRetrieval, traversal_search


@dataclass(frozen=True)
class TreeNode:
    node_id: str
    level: int
    child_ids: tuple[str, ...]
    source_chunk_ids: tuple[str, ...]
    source_pages: tuple[int, ...]
    embedding: tuple[float, ...]


class TreeValidationError(ValueError):
    pass


@dataclass(frozen=True)
class TraversalResult:
    visited_ids: tuple[str, ...]
    leaf_ids: tuple[str, ...]


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    denominator = math.sqrt(sum(value * value for value in left)) * math.sqrt(
        sum(value * value for value in right)
    )
    if not denominator:
        raise TreeValidationError("Embedding cero.")
    return numerator / denominator


def validate_tree(nodes: Sequence[TreeNode], leaf_chunk_ids: set[str]) -> str:
    try:
        by_id = {node.node_id: node for node in nodes}
        if len(by_id) != len(nodes):
            raise TreeValidationError("node_id duplicado.")
        referenced = [child_id for node in nodes for child_id in node.child_ids]
        if set(referenced) - set(by_id):
            raise TreeValidationError("Hijo inexistente.")
        roots = [node for node in nodes if node.node_id not in referenced]
        if len(roots) != 1:
            raise TreeValidationError("El árbol debe tener una raíz.")
        root = roots[0]
        visited: set[str] = set()
        active: set[str] = set()

        def visit(node: TreeNode) -> None:
            if node.node_id in active:
                raise TreeValidationError("Ciclo detectado.")
            if node.node_id in visited:
                return
            active.add(node.node_id)
            children = [by_id[child_id] for child_id in node.child_ids]
            if children:
                chunks = sorted({item for child in children for item in child.source_chunk_ids})
                pages = sorted({item for child in children for item in child.source_pages})
                if sorted(node.source_chunk_ids) != chunks:
                    raise TreeValidationError("Chunks fuente incompletos.")
                if sorted(node.source_pages) != pages:
                    raise TreeValidationError("páginas fuente incompletas.")
                for child in children:
                    if child.level >= node.level:
                        raise TreeValidationError("Niveles inválidos.")
                    visit(child)
            elif not set(node.source_chunk_ids).issubset(leaf_chunk_ids):
                raise TreeValidationError("Hoja no resoluble.")
            active.remove(node.node_id)
            visited.add(node.node_id)

        visit(root)
        if visited != set(by_id):
            raise TreeValidationError("Hay nodos huérfanos.")
        return root.node_id
    except TreeValidationError:
        raise
    except Exception as exc:
        raise TreeValidationError(str(exc)) from exc


def collapsed_retrieve(
    nodes: Sequence[TreeNode], query_embedding: Sequence[float], *, limit: int = 5
) -> list[str]:
    ordered = sorted(
        nodes,
        key=lambda node: (-_cosine(query_embedding, node.embedding), -node.level, node.node_id),
    )
    return [node.node_id for node in ordered[:limit]]


def traverse_retrieve(
    nodes: Sequence[TreeNode], query_embedding: Sequence[float], *, node_budget: int = 8
) -> TraversalResult:
    by_id = {node.node_id: node for node in nodes}
    root_id = validate_tree(nodes, {item for node in nodes for item in node.source_chunk_ids})
    frontier = [root_id]
    visited: list[str] = []
    leaf_ids: list[str] = []
    while frontier and len(visited) < node_budget:
        node_id = frontier.pop(0)
        node = by_id[node_id]
        visited.append(node_id)
        if not node.child_ids:
            leaf_ids.extend(item for item in node.source_chunk_ids if item not in leaf_ids)
            continue
        children = sorted(
            (by_id[child_id] for child_id in node.child_ids),
            key=lambda child: (-_cosine(query_embedding, child.embedding), child.node_id),
        )
        frontier = [child.node_id for child in children] + frontier
    return TraversalResult(tuple(visited), tuple(leaf_ids))


def validate_and_traverse(
    nodes: Sequence[RaptorNode],
    query_embedding: Sequence[float],
    *,
    max_visited: int = 6,
) -> tuple[TreeValidation, TreeRetrieval]:
    validation = _validate_tree(nodes)
    result = traversal_search(
        query_embedding,
        nodes,
        top_k=3,
        beam_width=2,
        max_visited=max_visited,
    )
    return validation, result
