from __future__ import annotations

import pytest

from exercises.s04.solution import (
    TreeNode,
    TreeValidationError,
    collapsed_retrieve,
    traverse_retrieve,
    validate_tree,
)


def tree() -> list[TreeNode]:
    return [
        TreeNode("root", 2, ("a", "b"), ("c1", "c2"), (2, 31), (0.7, 0.7)),
        TreeNode("a", 1, ("leaf-1",), ("c1",), (2,), (1.0, 0.0)),
        TreeNode("b", 1, ("leaf-2",), ("c2",), (31,), (0.0, 1.0)),
        TreeNode("leaf-1", 0, (), ("c1",), (2,), (1.0, 0.0)),
        TreeNode("leaf-2", 0, (), ("c2",), (31,), (0.0, 1.0)),
    ]


def test_tree_is_complete_and_retrieval_strategies_are_bounded() -> None:
    nodes = tree()
    assert validate_tree(nodes, {"c1", "c2"}) == "root"
    assert collapsed_retrieve(nodes, (1.0, 0.0), limit=2) == ["a", "leaf-1"]
    traversal = traverse_retrieve(nodes, (1.0, 0.0), node_budget=3)
    assert traversal.visited_ids == ("root", "a", "leaf-1")
    assert traversal.leaf_ids == ("c1",)


def test_tree_rejects_cycles_or_incomplete_source_pages() -> None:
    nodes = tree()
    broken = [
        TreeNode("root", 2, ("a", "b"), ("c1", "c2"), (2,), (0.7, 0.7)),
        *nodes[1:],
    ]
    with pytest.raises(TreeValidationError, match="páginas fuente"):
        validate_tree(broken, {"c1", "c2"})

    cyclic = [
        TreeNode("root", 2, ("a",), ("c1",), (2,), (1.0, 0.0)),
        TreeNode("a", 1, ("root",), ("c1",), (2,), (1.0, 0.0)),
    ]
    with pytest.raises(TreeValidationError):
        validate_tree(cyclic, {"c1"})
