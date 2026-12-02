"""Piezas puras y auditables que comparten las demos de secciones 3 y 4."""

from __future__ import annotations

import hashlib
import json
import math
import re
import statistics
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT, PROJECT_ROOT
from rag_course.manifests import sha256_file
from rag_course.retrieval.rrf import reciprocal_rank_fusion

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*")
RRF_K = 60


@dataclass(frozen=True)
class CourseChunk:
    chunk_id: str
    document_id: str
    tenant_id: str
    allowed_roles: tuple[str, ...]
    page_start: int
    page_end: int
    page_content: str
    embed_text: str
    section_path: tuple[str, ...] = ()

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any]) -> CourseChunk:
        metadata = dict(row.get("metadata") or {})

        def field(name: str, default: Any = None) -> Any:
            return row.get(name, metadata.get(name, default))

        roles = field("allowed_roles", ())
        if isinstance(roles, str):
            roles = [item.strip() for item in roles.split(",") if item.strip()]
        sections = field("section_path", ())
        if isinstance(sections, str):
            sections = [item.strip() for item in sections.split(" > ") if item.strip()]
        page_start = int(field("page_start", 0) or 0)
        return cls(
            chunk_id=str(field("chunk_id") or field("id")),
            document_id=str(field("document_id")),
            tenant_id=str(field("tenant_id")),
            allowed_roles=tuple(str(role) for role in roles),
            page_start=page_start,
            page_end=int(field("page_end", page_start) or page_start),
            page_content=str(field("page_content", field("text", ""))),
            embed_text=str(field("embed_text", field("page_content", field("text", "")))),
            section_path=tuple(str(item) for item in sections),
        )


@dataclass(frozen=True)
class RankedHit:
    chunk_id: str
    document_id: str
    tenant_id: str
    page_start: int
    page_end: int
    page_content: str
    embed_text: str | None = None
    dense_score: float | None = None
    dense_rank: int | None = None
    lexical_score: float | None = None
    lexical_rank: int | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None

    @classmethod
    def from_chunk(cls, chunk: CourseChunk, **scores: Any) -> RankedHit:
        return cls(
            chunk_id=chunk.chunk_id,
            document_id=chunk.document_id,
            tenant_id=chunk.tenant_id,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            page_content=chunk.page_content,
            embed_text=chunk.embed_text,
            **scores,
        )


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def load_chunks(path: str | Path = ARTIFACTS_ROOT / "chunks.jsonl") -> list[CourseChunk]:
    return [CourseChunk.from_mapping(row) for row in read_jsonl(path)]


def load_golden_rows(
    path: str | Path = DATA_ROOT / "eval" / "golden.jsonl",
) -> list[dict[str, Any]]:
    return read_jsonl(path)


def _vector(value: Any) -> list[float] | None:
    if isinstance(value, list) and value and all(isinstance(item, int | float) for item in value):
        return [float(item) for item in value]
    return None


def load_embedding_map(root: str | Path = ARTIFACTS_ROOT / "embeddings") -> dict[str, list[float]]:
    """Carga JSON/JSONL sin asumir el nombre final del archivo del backbone."""
    base = Path(root)
    found: dict[str, list[float]] = {}
    manifest_path = base / "manifest.json"
    if manifest_path.exists():
        import numpy as np

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for group in manifest.get("groups", {}).values():
            relative = group.get("path")
            entries = group.get("entries", [])
            if not relative or not entries:
                continue
            array_path = PROJECT_ROOT / str(relative)
            if not array_path.exists() or array_path.suffix != ".npy":
                continue
            if group.get("sha256") and sha256_file(array_path) != group["sha256"]:
                raise ValueError(f"Hash de embeddings inválido: {array_path}")
            matrix = np.load(array_path, allow_pickle=False)
            if len(matrix) != int(group.get("count", len(entries))):
                raise ValueError(f"Conteo de embeddings inválido: {array_path}")
            for entry in entries:
                found[str(entry["id"])] = matrix[int(entry["index"])].astype(float).tolist()

    records: list[Mapping[str, Any]] = []
    for path in sorted(base.rglob("*.jsonl")):
        records.extend(read_jsonl(path))
    for path in sorted(base.rglob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            records.extend(item for item in payload if isinstance(item, dict))
        elif isinstance(payload, dict):
            for key in ("items", "records", "embeddings"):
                values = payload.get(key)
                if isinstance(values, list):
                    records.extend(item for item in values if isinstance(item, dict))
    for row in records:
        item_id = row.get("chunk_id") or row.get("query_id") or row.get("id")
        vector = _vector(row.get("embedding")) or _vector(row.get("vector"))
        if item_id and vector:
            found[str(item_id)] = vector
    return found


def cosine(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        raise ValueError("Los vectores deben tener la misma dimensión.")
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    return numerator / (left_norm * right_norm) if left_norm and right_norm else 0.0


def authorized_chunks(
    chunks: Iterable[CourseChunk], *, tenant_id: str, role: str
) -> list[CourseChunk]:
    return [
        chunk
        for chunk in chunks
        if chunk.tenant_id == tenant_id and role in set(chunk.allowed_roles)
    ]


def dense_rank(
    query_vector: Sequence[float],
    chunks: Sequence[CourseChunk],
    embeddings: Mapping[str, Sequence[float]],
    *,
    tenant_id: str,
    role: str,
    limit: int = 10,
) -> list[RankedHit]:
    scored = [
        (chunk, cosine(query_vector, embeddings[chunk.chunk_id]))
        for chunk in authorized_chunks(chunks, tenant_id=tenant_id, role=role)
        if chunk.chunk_id in embeddings
    ]
    scored.sort(key=lambda item: (-item[1], item[0].chunk_id))
    return [
        RankedHit.from_chunk(chunk, dense_score=score, dense_rank=rank)
        for rank, (chunk, score) in enumerate(scored[:limit], start=1)
    ]


def tokens(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_PATTERN.finditer(text)]


def lexical_rank(
    query: str,
    chunks: Sequence[CourseChunk],
    *,
    tenant_id: str,
    role: str,
    limit: int = 10,
) -> list[RankedHit]:
    query_terms = tokens(query)
    corpus = authorized_chunks(chunks, tenant_id=tenant_id, role=role)
    document_frequency = {
        term: sum(term in set(tokens(chunk.embed_text)) for chunk in corpus) for term in query_terms
    }
    scored: list[tuple[CourseChunk, float]] = []
    for chunk in corpus:
        chunk_terms = tokens(chunk.embed_text)
        counts = {term: chunk_terms.count(term) for term in query_terms}
        score = sum(
            count * math.log((len(corpus) + 1) / (document_frequency[term] + 0.5))
            for term, count in counts.items()
        )
        exact_codes = [term for term in query_terms if "-" in term and term in chunk_terms]
        score += 4.0 * len(exact_codes)
        if score > 0:
            scored.append((chunk, score))
    scored.sort(key=lambda item: (-item[1], item[0].chunk_id))
    return [
        RankedHit.from_chunk(chunk, lexical_score=score, lexical_rank=rank)
        for rank, (chunk, score) in enumerate(scored[:limit], start=1)
    ]


def rrf_fuse(
    rankings: Sequence[Sequence[RankedHit]], *, k: int = RRF_K, limit: int = 10
) -> list[RankedHit]:
    """Fusiona posiciones 1-based y conserva scores/ranks por canal."""
    if k <= 0:
        raise ValueError("RRF k debe ser positivo.")
    by_id: dict[str, RankedHit] = {}
    scores: dict[str, float] = {}
    for ranking in rankings:
        seen: set[str] = set()
        for position, hit in enumerate(ranking, start=1):
            if hit.chunk_id in seen:
                continue
            seen.add(hit.chunk_id)
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + position)
            current = by_id.get(hit.chunk_id)
            if current is None:
                by_id[hit.chunk_id] = hit
            else:
                by_id[hit.chunk_id] = RankedHit(
                    chunk_id=current.chunk_id,
                    document_id=current.document_id,
                    tenant_id=current.tenant_id,
                    page_start=current.page_start,
                    page_end=current.page_end,
                    page_content=current.page_content,
                    embed_text=current.embed_text or hit.embed_text,
                    dense_score=current.dense_score
                    if current.dense_score is not None
                    else hit.dense_score,
                    dense_rank=current.dense_rank
                    if current.dense_rank is not None
                    else hit.dense_rank,
                    lexical_score=(
                        current.lexical_score
                        if current.lexical_score is not None
                        else hit.lexical_score
                    ),
                    lexical_rank=(
                        current.lexical_rank
                        if current.lexical_rank is not None
                        else hit.lexical_rank
                    ),
                )
    shared = reciprocal_rank_fusion(
        {
            f"channel_{index}": [hit.chunk_id for hit in ranking]
            for index, ranking in enumerate(rankings)
        },
        k=k,
        limit=limit,
    )
    ordered = [item.item_id for item in shared]
    return [
        RankedHit(**{**asdict(by_id[item_id]), "rrf_score": scores[item_id]}) for item_id in ordered
    ]


def percentile(values: Sequence[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * quantile)))
    return ordered[index]


def latency_summary(values: Sequence[float]) -> dict[str, float]:
    return {
        "p50_ms": round(statistics.median(values), 3) if values else 0.0,
        "p95_ms": round(percentile(values, 0.95), 3),
    }


@dataclass(frozen=True)
class RaptorNode:
    node_id: str
    level: int
    child_ids: tuple[str, ...]
    source_chunk_ids: tuple[str, ...]
    source_pages: tuple[int, ...]
    text: str
    embedding: tuple[float, ...]
    summary_sha256: str
    model_id: str
    prompt_version: str

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any]) -> RaptorNode:
        return cls(
            node_id=str(row["node_id"]),
            level=int(row["level"]),
            child_ids=tuple(str(item) for item in row.get("child_ids", ())),
            source_chunk_ids=tuple(str(item) for item in row.get("source_chunk_ids", ())),
            source_pages=tuple(int(item) for item in row.get("source_pages", ())),
            text=str(row.get("text") or row.get("summary") or ""),
            embedding=tuple(float(item) for item in row.get("embedding", ())),
            summary_sha256=str(row.get("summary_sha256") or row.get("summary_hash") or ""),
            model_id=str(row.get("model_id", "none")),
            prompt_version=str(row.get("prompt_version", "leaf-v1")),
        )

    def as_json(self) -> dict[str, Any]:
        return asdict(self)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_raptor_tree(nodes: Sequence[RaptorNode], chunks: Mapping[str, CourseChunk]) -> str:
    by_id = {node.node_id: node for node in nodes}
    if len(by_id) != len(nodes):
        raise ValueError("node_id duplicado")
    referenced = {child for node in nodes for child in node.child_ids}
    missing = referenced - by_id.keys()
    if missing:
        raise ValueError(f"hijos inexistentes: {sorted(missing)}")
    roots = set(by_id) - referenced
    if len(roots) != 1:
        raise ValueError(f"se esperaba un root, hay {len(roots)}")
    root = next(iter(roots))
    visiting: set[str] = set()
    visited: set[str] = set()

    def walk(node_id: str) -> tuple[set[str], set[int]]:
        if node_id in visiting:
            raise ValueError("ciclo detectado")
        if node_id in visited:
            raise ValueError("nodo con más de un padre")
        visiting.add(node_id)
        node = by_id[node_id]
        if not node.child_ids:
            if len(node.source_chunk_ids) != 1 or node.source_chunk_ids[0] not in chunks:
                raise ValueError(f"hoja no resoluble: {node_id}")
            source = chunks[node.source_chunk_ids[0]]
            source_ids = {source.chunk_id}
            pages = set(range(source.page_start, source.page_end + 1))
        else:
            source_ids: set[str] = set()
            pages: set[int] = set()
            for child in node.child_ids:
                child_ids, child_pages = walk(child)
                source_ids.update(child_ids)
                pages.update(child_pages)
            if source_ids != set(node.source_chunk_ids):
                raise ValueError(f"provenance de chunks incompleto: {node_id}")
        if pages != set(node.source_pages):
            raise ValueError(f"provenance de páginas incompleto: {node_id}")
        visiting.remove(node_id)
        visited.add(node_id)
        return source_ids, pages

    walk(root)
    if visited != set(by_id):
        raise ValueError("hay nodos huérfanos")
    return root


def collapsed_tree_rank(
    nodes: Sequence[RaptorNode], query_embedding: Sequence[float], *, limit: int = 5
) -> list[tuple[RaptorNode, float]]:
    scored = [(node, cosine(node.embedding, query_embedding)) for node in nodes]
    scored.sort(key=lambda item: (-item[1], item[0].node_id))
    return scored[:limit]


def traverse_tree(
    nodes: Sequence[RaptorNode],
    query_embedding: Sequence[float],
    *,
    root_id: str,
    node_budget: int = 8,
) -> tuple[list[RaptorNode], list[str]]:
    """Visita el mejor hijo primero; devuelve hojas y trace completo."""
    by_id = {node.node_id: node for node in nodes}
    frontier = [root_id]
    visited: list[str] = []
    leaves: list[RaptorNode] = []
    while frontier and len(visited) < node_budget:
        node_id = frontier.pop(0)
        if node_id in visited:
            continue
        node = by_id[node_id]
        visited.append(node_id)
        if not node.child_ids:
            leaves.append(node)
            continue
        children = sorted(
            node.child_ids,
            key=lambda child: (-cosine(by_id[child].embedding, query_embedding), child),
        )
        frontier = children + frontier
    return leaves, visited


def dump_jsonl(path: str | Path, rows: Iterable[Mapping[str, Any]]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "".join(json.dumps(dict(row), ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
        newline="\n",
    )
