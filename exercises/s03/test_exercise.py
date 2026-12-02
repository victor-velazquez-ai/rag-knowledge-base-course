from __future__ import annotations

import math

import pytest

from exercises.s03.solution import rrf_deduplicated


def test_rrf_orden_deduplicacion_y_formula() -> None:
    dense = ["a", "b", "b", "c"]
    lexical = ["b", "d", "a"]
    dense_before = list(dense)
    lexical_before = list(lexical)
    result = rrf_deduplicated({"dense": dense, "lexical": lexical}, k=60, limit=3)
    assert [item_id for item_id, _ in result] == ["b", "a", "d"]
    assert math.isclose(dict(result)["b"], 1 / 62 + 1 / 61)
    assert dense == dense_before and lexical == lexical_before


def test_shortlist_esta_acotado() -> None:
    result = rrf_deduplicated({"one": ["a", "b"], "two": ["c", "d"]}, limit=2)
    assert len(result) == 2


def test_parametros_invalidos_fallan_cerrado() -> None:
    with pytest.raises(ValueError):
        rrf_deduplicated({"one": ["a"]}, k=0)
