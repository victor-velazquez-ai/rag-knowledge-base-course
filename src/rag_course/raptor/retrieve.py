"""Retrieval sobre hojas, collapsed tree y traversal acotado."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from psycopg.types.json import Jsonb

from .build import RaptorNode, SourcePage, tree_digest, validate_tree

RAPTOR_TABLE = "raptor_nodes"
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class CursorLike(Protocol):
    def fetchall(self) -> list[tuple[Any, ...]]: ...


class ConnectionLike(Protocol):
    def execute(self, query: str, params: tuple[Any, ...] = ()) -> CursorLike: ...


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


def span_coverage_at_k(
    required_chunk_ids: Sequence[str],
    hits: Sequence[TreeHit],
    *,
    k: int = 5,
) -> float:
    """Mide qué fracción de spans obligatorios cubren los primeros nodos."""
    if k <= 0:
        raise ValueError("k debe ser positivo.")
    required = set(required_chunk_ids)
    if not required:
        return 0.0
    covered = {
        chunk_id for hit in hits[:k] for chunk_id in hit.source_chunk_ids if chunk_id in required
    }
    return len(covered) / len(required)


def _qualified_table(schema: str) -> str:
    if not _IDENTIFIER.fullmatch(schema):
        raise ValueError("Schema RAPTOR fuera de la allowlist.")
    return f'"{schema}"."{RAPTOR_TABLE}"'


def _vector_literal(vector: Sequence[float]) -> str:
    if not vector:
        raise ValueError("El vector de consulta no puede estar vacío.")
    return "[" + ",".join(format(float(value), ".9g") for value in vector) + "]"


def index_tree_postgres(
    connection: ConnectionLike,
    schema: str,
    tenant_id: str,
    allowed_roles: Sequence[str],
    document_id: str,
    nodes: Sequence[RaptorNode],
) -> dict[str, Any]:
    """Reemplaza atómicamente los nodos del manual en una tabla pgvector."""
    validation = validate_tree(nodes)
    dimensions = {len(node.embedding) for node in nodes}
    if len(dimensions) != 1:
        raise ValueError("Los nodos RAPTOR deben compartir dimensión de embedding.")
    if not tenant_id or not allowed_roles:
        raise ValueError("El árbol RAPTOR exige tenant y roles autorizados.")
    dimension = dimensions.pop()
    table = _qualified_table(schema)
    connection.execute(
        f"""
CREATE TABLE IF NOT EXISTS {table} (
  node_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  allowed_roles JSONB NOT NULL,
  document_id TEXT NOT NULL,
  level INTEGER NOT NULL,
  child_ids JSONB NOT NULL,
  source_chunk_ids JSONB NOT NULL,
  source_pages JSONB NOT NULL,
  content TEXT NOT NULL,
  embedding vector({dimension}) NOT NULL,
  token_count INTEGER NOT NULL,
  tree_digest TEXT NOT NULL
)
""".strip(),
        (),
    )
    digest = tree_digest(nodes)
    connection.execute(f"DELETE FROM {table} WHERE document_id = %s", (document_id,))
    for node in nodes:
        connection.execute(
            f"""
INSERT INTO {table} (
  node_id, tenant_id, allowed_roles, document_id, level,
  child_ids, source_chunk_ids, source_pages,
  content, embedding, token_count, tree_digest
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector, %s, %s)
""".strip(),
            (
                node.node_id,
                tenant_id,
                Jsonb(list(allowed_roles)),
                document_id,
                node.level,
                Jsonb(node.child_ids),
                Jsonb(node.source_chunk_ids),
                Jsonb([page.model_dump() for page in node.source_pages]),
                node.text,
                _vector_literal(node.embedding),
                node.token_count,
                digest,
            ),
        )
    return {
        "schema": schema,
        "table": RAPTOR_TABLE,
        "tenant_id": tenant_id,
        "allowed_roles": list(allowed_roles),
        "document_id": document_id,
        "node_count": validation.node_count,
        "embedding_dimensions": dimension,
        "tree_digest": digest,
    }


def _tree_hits(rows: Sequence[tuple[Any, ...]]) -> list[TreeHit]:
    return [
        TreeHit(
            node_id=str(node_id),
            level=int(level),
            score=float(score),
            source_chunk_ids=tuple(str(item) for item in source_chunk_ids),
            source_pages=tuple(SourcePage.model_validate(item) for item in source_pages),
            token_count=int(token_count),
        )
        for node_id, level, score, source_chunk_ids, source_pages, token_count, _ in rows
    ]


def _postgres_search(
    connection: ConnectionLike,
    schema: str,
    document_id: str,
    tenant_id: str,
    role: str,
    query_embedding: Sequence[float],
    *,
    top_k: int,
    leaves_only: bool,
) -> TreeRetrieval:
    if top_k <= 0:
        raise ValueError("top_k debe ser positivo.")
    table = _qualified_table(schema)
    level_filter = "  AND level = 0\n" if leaves_only else ""
    rows = connection.execute(
        f"""
WITH request AS (SELECT %s::vector AS query_embedding)
SELECT
  node_id, level, 1 - (embedding <=> request.query_embedding) AS score,
  source_chunk_ids, source_pages, token_count, child_ids
FROM {table}
CROSS JOIN request
WHERE tenant_id = %s
  AND allowed_roles ? %s
  AND document_id = %s
{level_filter.rstrip()}
ORDER BY embedding <=> request.query_embedding, level DESC, node_id
LIMIT %s
""".strip(),
        (_vector_literal(query_embedding), tenant_id, role, document_id, top_k),
    ).fetchall()
    hits = tuple(_tree_hits(rows))
    strategy = "leaves" if leaves_only else "collapsed_tree"
    return TreeRetrieval(
        strategy=strategy,
        hits=hits,
        visited_node_ids=tuple(hit.node_id for hit in hits),
        context_tokens=sum(hit.token_count for hit in hits),
    )


def postgres_leaf_search(
    connection: ConnectionLike,
    schema: str,
    document_id: str,
    query_embedding: Sequence[float],
    *,
    tenant_id: str,
    role: str,
    top_k: int = 5,
) -> TreeRetrieval:
    return _postgres_search(
        connection,
        schema,
        document_id,
        tenant_id,
        role,
        query_embedding,
        top_k=top_k,
        leaves_only=True,
    )


def postgres_collapsed_tree_search(
    connection: ConnectionLike,
    schema: str,
    document_id: str,
    query_embedding: Sequence[float],
    *,
    tenant_id: str,
    role: str,
    top_k: int = 5,
) -> TreeRetrieval:
    return _postgres_search(
        connection,
        schema,
        document_id,
        tenant_id,
        role,
        query_embedding,
        top_k=top_k,
        leaves_only=False,
    )


def _postgres_nodes(
    connection: ConnectionLike,
    table: str,
    document_id: str,
    tenant_id: str,
    role: str,
    query_embedding: Sequence[float],
    node_ids: Sequence[str],
) -> list[tuple[TreeHit, tuple[str, ...]]]:
    if not node_ids:
        return []
    rows = connection.execute(
        f"""
WITH request AS (SELECT %s::vector AS query_embedding)
SELECT
  node_id, level, 1 - (embedding <=> request.query_embedding) AS score,
  source_chunk_ids, source_pages, token_count, child_ids
FROM {table}
CROSS JOIN request
WHERE tenant_id = %s
  AND allowed_roles ? %s
  AND document_id = %s
  AND node_id = ANY(%s)
ORDER BY embedding <=> request.query_embedding, level DESC, node_id
""".strip(),
        (_vector_literal(query_embedding), tenant_id, role, document_id, list(node_ids)),
    ).fetchall()
    hits = _tree_hits(rows)
    return [(hit, tuple(str(item) for item in row[6])) for hit, row in zip(hits, rows, strict=True)]


def postgres_traversal_search(
    connection: ConnectionLike,
    schema: str,
    document_id: str,
    query_embedding: Sequence[float],
    *,
    tenant_id: str,
    role: str,
    root_id: str,
    top_k: int = 5,
    beam_width: int = 2,
    max_visited: int = 12,
) -> TreeRetrieval:
    """Recorre hijos puntuados por pgvector sin cargar el árbol en NumPy."""
    if top_k < 1 or beam_width < 1 or max_visited < 1:
        raise ValueError("top_k, beam_width y max_visited deben ser positivos.")
    table = _qualified_table(schema)
    frontier = _postgres_nodes(
        connection,
        table,
        document_id,
        tenant_id,
        role,
        query_embedding,
        [root_id],
    )
    reached: list[TreeHit] = []
    visited: list[str] = []
    while frontier and len(visited) < max_visited:
        frontier.sort(key=lambda item: (-item[0].score, item[0].node_id))
        hit, child_ids = frontier.pop(0)
        if hit.node_id in visited:
            continue
        visited.append(hit.node_id)
        reached.append(hit)
        children = _postgres_nodes(
            connection,
            table,
            document_id,
            tenant_id,
            role,
            query_embedding,
            child_ids,
        )
        frontier.extend(children[:beam_width])
    reached.sort(key=lambda hit: (-hit.score, -hit.level, hit.node_id))
    hits = tuple(reached[:top_k])
    return TreeRetrieval(
        strategy="traversal",
        hits=hits,
        visited_node_ids=tuple(visited),
        context_tokens=sum(hit.token_count for hit in hits),
    )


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
