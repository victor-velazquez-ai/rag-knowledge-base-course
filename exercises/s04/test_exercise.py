from __future__ import annotations

import hashlib

import pytest

from exercises.s04.solution import validate_and_traverse
from rag_course.raptor.build import LeafInput, SummaryResult, build_tree, validate_tree
from rag_course.testing import DeterministicEmbeddings


def tree():
    embedder = DeterministicEmbeddings(dimensions=8)
    texts = [
        "Opening operations.",
        "Facilities readiness.",
        "Downtime escalation.",
        "Closing operations.",
    ]
    leaves = [
        LeafInput(
            chunk_id=f"c{index}",
            document_id="NSH-OPS-410",
            page_start=index,
            page_end=index,
            text=text,
            embedding=embedder.embed_query(text),
        )
        for index, text in enumerate(texts, 1)
    ]

    def summarize(children, level):
        text = " ".join(child.text for child in children)
        return SummaryResult(
            text=text,
            model_id="fake",
            request_hash=hashlib.sha256(f"{level}:{text}".encode()).hexdigest(),
            cache_hit=True,
        )

    return build_tree(
        leaves,
        summarize=summarize,
        embed_texts=lambda values: embedder.embed_documents(list(values)),
        max_children=2,
    )


def test_arbol_valido_no_tiene_huerfanos_y_conserva_paginas() -> None:
    nodes = tree()
    query = DeterministicEmbeddings(dimensions=8).embed_query("downtime escalation")
    validation, retrieval = validate_and_traverse(nodes, query, max_visited=5)
    assert validation.orphan_count == 0
    assert validation.source_page_count == 4
    assert retrieval.visited_nodes <= 5
    assert retrieval.hits


def test_child_inexistente_falla() -> None:
    nodes = tree()
    validation = validate_tree(nodes)
    broken = [
        node.model_copy(update={"child_ids": [*node.child_ids, "missing"]})
        if node.node_id == validation.root_id
        else node
        for node in nodes
    ]
    with pytest.raises(ValueError, match="inexistentes"):
        validate_tree(broken)
