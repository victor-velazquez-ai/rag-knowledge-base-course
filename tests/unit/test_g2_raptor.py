from __future__ import annotations

import hashlib

import pytest

from rag_course.budget import CachedChatResult, CachedEmbeddingResult
from rag_course.raptor.build import (
    LeafInput,
    SummaryResult,
    build_tree,
    openai_summarizer,
    openai_summary_embeddings,
    validate_tree,
)
from rag_course.raptor.retrieve import (
    collapsed_tree_search,
    index_tree_postgres,
    leaf_search,
    postgres_collapsed_tree_search,
    postgres_leaf_search,
    postgres_traversal_search,
    span_coverage_at_k,
    traversal_search,
)
from rag_course.testing import DeterministicEmbeddings


def inputs() -> list[LeafInput]:
    embedder = DeterministicEmbeddings(dimensions=8)
    texts = [
        "Opening checklist and daily huddle on page one.",
        "Facilities inspection and supply readiness on page two.",
        "Downtime communication and escalation on page three.",
        "Closing reconciliation and security checks on page four.",
        "Training cadence and quarterly review on page five.",
    ]
    vectors = embedder.embed_documents(texts)
    return [
        LeafInput(
            chunk_id=f"chunk-{index}",
            document_id="NSH-OPS-410",
            page_start=index,
            page_end=index,
            text=text,
            embedding=vector,
        )
        for index, (text, vector) in enumerate(zip(texts, vectors, strict=True), 1)
    ]


def summarize(children, level: int) -> SummaryResult:
    text = f"Level {level}: " + " ".join(child.text for child in children)
    return SummaryResult(
        text=text,
        model_id="deterministic-fake",
        request_hash=hashlib.sha256(text.encode()).hexdigest(),
        cache_hit=True,
    )


def embed(texts):
    return DeterministicEmbeddings(dimensions=8).embed_documents(list(texts))


def test_build_tree_es_determinista_y_conserva_todas_las_paginas() -> None:
    first = build_tree(inputs(), summarize=summarize, embed_texts=embed, max_children=2)
    second = build_tree(inputs(), summarize=summarize, embed_texts=embed, max_children=2)
    validation = validate_tree(first)
    assert validation.leaf_count == 5
    assert validation.orphan_count == 0
    assert validation.source_page_count == 5
    assert [node.node_id for node in first] == [node.node_id for node in second]
    root = next(node for node in first if node.node_id == validation.root_id)
    assert {(page.document_id, page.page) for page in root.source_pages} == {
        ("NSH-OPS-410", page) for page in range(1, 6)
    }


def test_validate_tree_detecta_provenance_incompleto() -> None:
    nodes = build_tree(inputs(), summarize=summarize, embed_texts=embed, max_children=2)
    validation = validate_tree(nodes)
    corrupted = [
        node.model_copy(update={"source_pages": node.source_pages[:-1]})
        if node.node_id == validation.root_id
        else node
        for node in nodes
    ]
    with pytest.raises(ValueError, match="source_pages"):
        validate_tree(corrupted)


def test_tres_estrategias_reportan_nodos_y_presupuesto_reales() -> None:
    nodes = build_tree(inputs(), summarize=summarize, embed_texts=embed, max_children=2)
    query = DeterministicEmbeddings(dimensions=8).embed_query("downtime escalation")
    leaves = leaf_search(query, nodes, top_k=3)
    collapsed = collapsed_tree_search(query, nodes, top_k=3)
    traversal = traversal_search(
        query,
        nodes,
        top_k=3,
        beam_width=2,
        max_visited=6,
    )
    assert leaves.strategy == "leaves" and len(leaves.hits) == 3
    assert collapsed.visited_nodes == len(nodes)
    assert traversal.visited_nodes <= 6
    assert traversal.context_tokens == sum(hit.token_count for hit in traversal.hits)
    assert all(result.context_tokens > 0 for result in (leaves, collapsed, traversal))


def test_span_coverage_cuenta_spans_requeridos_y_no_nodos() -> None:
    nodes = build_tree(inputs(), summarize=summarize, embed_texts=embed, max_children=2)
    query = DeterministicEmbeddings(dimensions=8).embed_query("downtime escalation")
    collapsed = collapsed_tree_search(query, nodes, top_k=3)
    required = ["chunk-1", "chunk-3", "chunk-5"]
    expected = {
        chunk_id
        for hit in collapsed.hits[:2]
        for chunk_id in hit.source_chunk_ids
        if chunk_id in required
    }
    assert span_coverage_at_k(required, collapsed.hits, k=2) == len(expected) / 3
    assert span_coverage_at_k([], collapsed.hits, k=2) == 0.0
    with pytest.raises(ValueError, match="positivo"):
        span_coverage_at_k(required, collapsed.hits, k=0)


class _Cursor:
    def __init__(self, rows=()):
        self._rows = list(rows)

    def fetchall(self):
        return self._rows


class _RecordingConnection:
    def __init__(self, rows=()):
        self.rows = list(rows)
        self.calls = []

    def execute(self, query, params=()):
        self.calls.append((query, params))
        return _Cursor(self.rows if query.lstrip().startswith("WITH request") else ())


def _db_row(node_id, level, score, source_ids, child_ids=()):
    return (
        node_id,
        level,
        score,
        list(source_ids),
        [{"document_id": "NSH-OPS-410", "page": 1}],
        20,
        list(child_ids),
    )


def test_arbol_se_indexa_y_busca_en_postgres_pgvector() -> None:
    nodes = build_tree(inputs(), summarize=summarize, embed_texts=embed, max_children=2)
    writer = _RecordingConnection()
    inventory = index_tree_postgres(
        writer,
        "northstar_health",
        "northstar-health",
        ["clinical_ops", "compliance"],
        "NSH-OPS-410",
        nodes,
    )
    assert inventory["node_count"] == len(nodes)
    assert "vector(8)" in writer.calls[0][0]
    assert writer.calls[1][1] == ("NSH-OPS-410",)
    assert len(writer.calls) == len(nodes) + 2

    rows = [_db_row("leaf-chunk-3", 0, 0.91, ["chunk-3"])]
    reader = _RecordingConnection(rows)
    leaves = postgres_leaf_search(
        reader,
        "northstar_health",
        "NSH-OPS-410",
        [1.0, 0.0],
        tenant_id="northstar-health",
        role="clinical_ops",
        top_k=1,
    )
    collapsed = postgres_collapsed_tree_search(
        reader,
        "northstar_health",
        "NSH-OPS-410",
        [1.0, 0.0],
        tenant_id="northstar-health",
        role="clinical_ops",
        top_k=1,
    )
    assert leaves.hits[0].source_chunk_ids == ("chunk-3",)
    assert leaves.strategy == "leaves" and collapsed.strategy == "collapsed_tree"
    assert "embedding <=> request.query_embedding" in reader.calls[0][0]
    assert "level = 0" in reader.calls[0][0]
    assert "level = 0" not in reader.calls[1][0]


class _TraversalConnection:
    def __init__(self):
        self.calls = []
        self.rows = {
            "root": _db_row("root", 2, 0.5, ["chunk-1", "chunk-2"], ["a", "b"]),
            "a": _db_row("a", 1, 0.9, ["chunk-1"], ["leaf-1"]),
            "b": _db_row("b", 1, 0.4, ["chunk-2"], ["leaf-2"]),
            "leaf-1": _db_row("leaf-1", 0, 0.95, ["chunk-1"]),
            "leaf-2": _db_row("leaf-2", 0, 0.3, ["chunk-2"]),
        }

    def execute(self, query, params=()):
        self.calls.append((query, params))
        ids = params[4]
        rows = sorted((self.rows[item] for item in ids), key=lambda row: -row[2])
        return _Cursor(rows)


def test_traversal_postgres_puntua_hijos_y_respeta_presupuesto() -> None:
    connection = _TraversalConnection()
    result = postgres_traversal_search(
        connection,
        "northstar_health",
        "NSH-OPS-410",
        [1.0, 0.0],
        tenant_id="northstar-health",
        role="clinical_ops",
        root_id="root",
        top_k=3,
        beam_width=1,
        max_visited=3,
    )
    assert result.visited_node_ids == ("root", "a", "leaf-1")
    assert result.visited_nodes == 3
    assert all("node_id = ANY" in query for query, _ in connection.calls)


def test_adaptadores_openai_de_raptor_usan_resultados_cacheables(monkeypatch) -> None:
    nodes = build_tree(inputs(), summarize=summarize, embed_texts=embed, max_children=2)

    def fake_chat(*args, **kwargs):
        assert kwargs["lesson_id"] == "rag-4-2"
        return CachedChatResult(
            content=[{"type": "text", "text": "Concise operational summary."}],
            model_id="gpt-6-luna",
            request_hash="chat-hash",
            cache_hit=True,
            input_tokens=10,
            output_tokens=4,
            cost_usd=0.000003,
            response_metadata={},
        )

    def fake_embeddings(texts, **kwargs):
        assert texts == ["one", "two"] and kwargs["lesson_id"] == "rag-4-2"
        return CachedEmbeddingResult(
            vectors=[[1.0, 0.0], [0.0, 1.0]],
            model_id="text-embedding-3-small",
            dimensions=2,
            request_hash="embed-hash",
            cache_hit=True,
            input_tokens=2,
            cost_usd=0.0,
        )

    monkeypatch.setattr("rag_course.raptor.build.budgeted_openai_chat", fake_chat)
    monkeypatch.setattr("rag_course.raptor.build.budgeted_openai_embeddings", fake_embeddings)
    result = openai_summarizer(nodes[:2], 1)
    assert result.text == "Concise operational summary."
    assert result.cache_hit and result.model_id == "gpt-6-luna"
    assert openai_summary_embeddings(["one", "two"]) == [[1.0, 0.0], [0.0, 1.0]]
