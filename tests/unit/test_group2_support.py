from __future__ import annotations

import pytest

from rag_course.demos._group2_runtime import heavy_capture_lock
from rag_course.demos._group2_support import (
    CourseChunk,
    RankedHit,
    RaptorNode,
    collapsed_tree_rank,
    dense_rank,
    lexical_rank,
    rrf_fuse,
    traverse_tree,
    validate_raptor_tree,
)


def chunk(
    chunk_id: str,
    text: str,
    *,
    tenant: str = "northstar-health",
    roles: tuple[str, ...] = ("employee",),
    page: int = 1,
) -> CourseChunk:
    return CourseChunk(chunk_id, "NSH-IT-520", tenant, roles, page, page, text, text)


def test_dense_and_lexical_filter_before_ranking() -> None:
    chunks = [
        chunk("allowed", "Recovery code NSH-IT-520", roles=("it_admin",)),
        chunk("forbidden", "Recovery code NSH-IT-520", roles=("compliance",)),
        chunk("other-tenant", "Recovery code NSH-IT-520", tenant="pinebridge-care"),
    ]
    embeddings = {item.chunk_id: [1.0, 0.0] for item in chunks}

    dense = dense_rank(
        [1.0, 0.0], chunks, embeddings, tenant_id="northstar-health", role="it_admin"
    )
    lexical = lexical_rank(
        "NSH-IT-520 recovery", chunks, tenant_id="northstar-health", role="it_admin"
    )

    assert [hit.chunk_id for hit in dense] == ["allowed"]
    assert [hit.chunk_id for hit in lexical] == ["allowed"]


def test_rrf_fuses_ranks_and_keeps_raw_channel_evidence() -> None:
    a = RankedHit("a", "d", "t", 1, 1, "a", dense_score=0.9, dense_rank=1)
    b_dense = RankedHit("b", "d", "t", 1, 1, "b", dense_score=0.8, dense_rank=2)
    b_lexical = RankedHit("b", "d", "t", 1, 1, "b", lexical_score=8.0, lexical_rank=1)

    fused = rrf_fuse([[a, b_dense], [b_lexical]], k=60)

    assert [hit.chunk_id for hit in fused] == ["b", "a"]
    assert fused[0].dense_score == 0.8
    assert fused[0].lexical_score == 8.0
    assert fused[0].rrf_score == pytest.approx(1 / 62 + 1 / 61)


def raptor_fixture() -> tuple[list[RaptorNode], dict[str, CourseChunk]]:
    chunks = {"c1": chunk("c1", "Opening", page=2), "c2": chunk("c2", "Closing", page=31)}
    nodes = [
        RaptorNode(
            "root",
            2,
            ("l1", "l2"),
            ("c1", "c2"),
            (2, 31),
            "all",
            (0.7, 0.7),
            "h",
            "gpt-6-luna",
            "v1",
        ),
        RaptorNode("l1", 0, (), ("c1",), (2,), "open", (1.0, 0.0), "h1", "none", "leaf-v1"),
        RaptorNode("l2", 0, (), ("c2",), (31,), "close", (0.0, 1.0), "h2", "none", "leaf-v1"),
    ]
    return nodes, chunks


def test_tree_validation_and_strategies_are_deterministic() -> None:
    nodes, chunks = raptor_fixture()
    assert validate_raptor_tree(nodes, chunks) == "root"
    assert [node.node_id for node, _ in collapsed_tree_rank(nodes, (1.0, 0.0), limit=2)] == [
        "l1",
        "root",
    ]
    leaves, trace = traverse_tree(nodes, (1.0, 0.0), root_id="root", node_budget=2)
    assert [node.node_id for node in leaves] == ["l1"]
    assert trace == ["root", "l1"]


def test_tree_rejects_incomplete_pages() -> None:
    nodes, chunks = raptor_fixture()
    broken = [
        RaptorNode(
            "root", 2, ("l1", "l2"), ("c1", "c2"), (2,), "all", (0.7, 0.7), "h", "gpt-6-luna", "v1"
        ),
        *nodes[1:],
    ]
    with pytest.raises(ValueError, match="páginas"):
        validate_raptor_tree(broken, chunks)


def test_heavy_capture_lock_es_exclusivo_y_se_limpia(tmp_path) -> None:
    lock_path = tmp_path / "heavy.lock"
    with heavy_capture_lock(
        "rag-test",
        lock_path=lock_path,
        minimum_memory_mb=0,
        poll_seconds=0.01,
    ) as gate:
        assert lock_path.exists()
        assert gate["minimum_memory_mb"] == 0
    assert not lock_path.exists()
