"""Construcción y validación de un árbol RAPTOR-style determinista."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from sklearn.cluster import AgglomerativeClustering

from rag_course.budget import budgeted_openai_chat, budgeted_openai_embeddings
from rag_course.manifests import sha256_text

PROMPT_VERSION = "raptor-summary-v3"


class SourcePage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    document_id: str
    page: int = Field(ge=1)


class LeafInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    document_id: str
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    text: str = Field(min_length=1)
    embedding: list[float] = Field(min_length=1)


class SummaryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    model_id: str
    request_hash: str
    cache_hit: bool
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class RaptorNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_id: str
    level: int = Field(ge=0)
    child_ids: list[str]
    source_chunk_ids: list[str]
    source_pages: list[SourcePage]
    text: str = Field(min_length=1)
    summary_hash: str
    model_id: str
    prompt_version: str
    embedding: list[float] = Field(min_length=1)
    token_count: int = Field(ge=1)
    request_hash: str | None = None
    cache_hit: bool | None = None
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0.0)

    @property
    def is_leaf(self) -> bool:
        return not self.child_ids


class TreeValidation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_count: int
    leaf_count: int
    root_id: str
    max_level: int
    orphan_count: int
    source_page_count: int


SummaryFn = Callable[[Sequence[RaptorNode], int], SummaryResult]
EmbeddingFn = Callable[[Sequence[str]], list[list[float]]]


def _token_count(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def _node_id(level: int, child_ids: Sequence[str]) -> str:
    digest = hashlib.sha256("\n".join(sorted(child_ids)).encode()).hexdigest()[:16]
    return f"raptor-l{level}-{digest}"


def _pages(document_id: str, page_start: int, page_end: int) -> list[SourcePage]:
    if page_end < page_start:
        raise ValueError("page_end no puede ser menor que page_start.")
    return [
        SourcePage(document_id=document_id, page=page) for page in range(page_start, page_end + 1)
    ]


def leaves_from_inputs(inputs: Sequence[LeafInput]) -> list[RaptorNode]:
    if not inputs:
        raise ValueError("El árbol necesita al menos una hoja.")
    if len({item.chunk_id for item in inputs}) != len(inputs):
        raise ValueError("Hay chunk_id duplicados en las hojas.")
    dimensions = {len(item.embedding) for item in inputs}
    if len(dimensions) != 1:
        raise ValueError("Todas las hojas deben usar la misma dimensión de embedding.")
    return [
        RaptorNode(
            node_id=f"leaf-{item.chunk_id}",
            level=0,
            child_ids=[],
            source_chunk_ids=[item.chunk_id],
            source_pages=_pages(item.document_id, item.page_start, item.page_end),
            text=item.text,
            summary_hash=sha256_text(item.text),
            model_id="source",
            prompt_version="none",
            embedding=item.embedding,
            token_count=_token_count(item.text),
        )
        for item in inputs
    ]


def _clusters(nodes: Sequence[RaptorNode], max_children: int) -> list[list[RaptorNode]]:
    if max_children < 2:
        raise ValueError("max_children debe ser al menos dos.")
    if len(nodes) <= max_children:
        return [sorted(nodes, key=lambda node: node.node_id)]
    n_clusters = math.ceil(len(nodes) / max_children)
    matrix = np.asarray([node.embedding for node in nodes], dtype=float)
    if not np.isfinite(matrix).all():
        raise ValueError("Los embeddings contienen valores no finitos.")
    if np.any(np.linalg.norm(matrix, axis=1) == 0):
        raise ValueError("Cosine clustering no acepta embeddings cero.")
    labels = AgglomerativeClustering(
        n_clusters=n_clusters,
        metric="cosine",
        linkage="average",
    ).fit_predict(matrix)
    grouped: dict[int, list[RaptorNode]] = {}
    for node, label in zip(nodes, labels.tolist(), strict=True):
        grouped.setdefault(int(label), []).append(node)
    clusters = [sorted(group, key=lambda node: node.node_id) for group in grouped.values()]
    return sorted(clusters, key=lambda group: group[0].node_id)


def _unique_pages(nodes: Iterable[RaptorNode]) -> list[SourcePage]:
    pages = {(page.document_id, page.page): page for node in nodes for page in node.source_pages}
    return [pages[key] for key in sorted(pages)]


def _unique_chunks(nodes: Iterable[RaptorNode]) -> list[str]:
    return sorted({chunk_id for node in nodes for chunk_id in node.source_chunk_ids})


def build_tree(
    leaves: Sequence[LeafInput],
    *,
    summarize: SummaryFn,
    embed_texts: EmbeddingFn,
    max_children: int = 4,
) -> list[RaptorNode]:
    """Agrupa, resume y embebe recursivamente hasta producir una raíz."""
    current = leaves_from_inputs(leaves)
    all_nodes = list(current)
    level = 1
    while len(current) > 1:
        parents: list[RaptorNode] = []
        groups = _clusters(current, max_children)
        summaries = [summarize(group, level) for group in groups]
        embeddings = embed_texts([summary.text for summary in summaries])
        if len(embeddings) != len(groups):
            raise RuntimeError("El embedder no devolvió un vector por resumen.")
        for group, summary, embedding in zip(groups, summaries, embeddings, strict=True):
            children = sorted(node.node_id for node in group)
            parents.append(
                RaptorNode(
                    node_id=_node_id(level, children),
                    level=level,
                    child_ids=children,
                    source_chunk_ids=_unique_chunks(group),
                    source_pages=_unique_pages(group),
                    text=summary.text,
                    summary_hash=sha256_text(summary.text),
                    model_id=summary.model_id,
                    prompt_version=PROMPT_VERSION,
                    embedding=embedding,
                    token_count=_token_count(summary.text),
                    request_hash=summary.request_hash,
                    cache_hit=summary.cache_hit,
                    input_tokens=summary.input_tokens,
                    output_tokens=summary.output_tokens,
                    cost_usd=summary.cost_usd,
                )
            )
        all_nodes.extend(parents)
        current = parents
        level += 1
    validate_tree(all_nodes)
    return all_nodes


def _content_text(content: object) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        texts = []
        for block in content:
            if isinstance(block, str):
                texts.append(block)
            elif isinstance(block, dict) and block.get("type") in {"text", "output_text"}:
                texts.append(str(block.get("text", "")))
        return "\n".join(texts).strip()
    return str(content).strip()


def openai_summarizer(
    children: Sequence[RaptorNode], level: int, *, lesson_cap_usd: float = 0.10
) -> SummaryResult:
    """Resume un cluster por el ledger compartido; su request queda cacheado."""
    sources = [
        {
            "node_id": child.node_id,
            "pages": [page.model_dump() for page in child.source_pages],
            "text": child.text,
        }
        for child in children
    ]
    result = budgeted_openai_chat(
        [
            {
                "role": "system",
                "content": (
                    "Summarize the supplied fictional internal operations passages in at most "
                    "120 words. Preserve procedures, exceptions, and named policy codes. "
                    "Do not add facts, advice, or citations. Return summary text only."
                ),
            },
            {
                "role": "user",
                "content": json.dumps({"level": level, "sources": sources}, ensure_ascii=False),
            },
        ],
        lesson_id="rag-4-2",
        max_output_tokens=180,
        lesson_cap_usd=lesson_cap_usd,
    )
    text = _content_text(result.content)
    if not text:
        raise RuntimeError("gpt-6-luna devolvió un summary vacío.")
    return SummaryResult(
        text=text,
        model_id=result.model_id,
        request_hash=result.request_hash,
        cache_hit=result.cache_hit,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        cost_usd=result.cost_usd,
    )


def openai_summary_embeddings(
    texts: Sequence[str], *, lesson_cap_usd: float = 0.10
) -> list[list[float]]:
    result = budgeted_openai_embeddings(
        texts,
        lesson_id="rag-4-2",
        lesson_cap_usd=lesson_cap_usd,
    )
    return result.vectors


def validate_tree(nodes: Sequence[RaptorNode]) -> TreeValidation:
    """Valida árbol, provenance, páginas completas y hashes de summaries."""
    if not nodes:
        raise ValueError("El árbol está vacío.")
    by_id = {node.node_id: node for node in nodes}
    if len(by_id) != len(nodes):
        raise ValueError("Hay node_id duplicados.")
    referenced = [child_id for node in nodes for child_id in node.child_ids]
    missing = sorted(set(referenced) - set(by_id))
    if missing:
        raise ValueError(f"Hay child_ids inexistentes: {missing}.")
    duplicate_parents = sorted(
        child_id for child_id in set(referenced) if referenced.count(child_id) > 1
    )
    if duplicate_parents:
        raise ValueError(f"Un nodo tiene más de un padre: {duplicate_parents}.")

    roots = [node for node in nodes if node.node_id not in set(referenced)]
    if len(roots) != 1:
        raise ValueError(f"Se esperaba una raíz y se encontraron {len(roots)}.")
    root = roots[0]
    visited: set[str] = set()
    active: set[str] = set()

    def visit(node_id: str) -> None:
        if node_id in active:
            raise ValueError("El árbol contiene un ciclo.")
        if node_id in visited:
            return
        active.add(node_id)
        node = by_id[node_id]
        if node.summary_hash != sha256_text(node.text):
            raise ValueError(f"summary_hash inválido en {node_id}.")
        if node.is_leaf:
            if node.level != 0 or len(node.source_chunk_ids) != 1:
                raise ValueError(f"Hoja inválida: {node_id}.")
        else:
            children = [by_id[child_id] for child_id in node.child_ids]
            if any(child.level != node.level - 1 for child in children):
                raise ValueError(f"Nivel inconsistente en {node_id}.")
            if node.source_chunk_ids != _unique_chunks(children):
                raise ValueError(f"source_chunk_ids incompletos en {node_id}.")
            if node.source_pages != _unique_pages(children):
                raise ValueError(f"source_pages incompletas en {node_id}.")
            for child in children:
                visit(child.node_id)
        active.remove(node_id)
        visited.add(node_id)

    visit(root.node_id)
    orphans = set(by_id) - visited
    if orphans:
        raise ValueError(f"Hay nodos huérfanos: {sorted(orphans)}.")
    leaves = [node for node in nodes if node.is_leaf]
    all_leaf_pages = _unique_pages(leaves)
    if root.source_pages != all_leaf_pages:
        raise ValueError("La raíz no conserva todas las páginas fuente.")
    return TreeValidation(
        node_count=len(nodes),
        leaf_count=len(leaves),
        root_id=root.node_id,
        max_level=max(node.level for node in nodes),
        orphan_count=0,
        source_page_count=len(root.source_pages),
    )


def write_tree_jsonl(path: str | Path, nodes: Sequence[RaptorNode]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = "\n".join(
        json.dumps(node.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)
        for node in sorted(nodes, key=lambda item: (item.level, item.node_id))
    )
    target.write_text(payload + "\n", encoding="utf-8", newline="\n")


def load_tree_jsonl(path: str | Path) -> list[RaptorNode]:
    return [
        RaptorNode.model_validate_json(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def tree_digest(nodes: Sequence[RaptorNode]) -> str:
    payload = "\n".join(
        node.model_dump_json(exclude={"embedding"})
        for node in sorted(nodes, key=lambda item: item.node_id)
    )
    return hashlib.sha256(payload.encode()).hexdigest()
