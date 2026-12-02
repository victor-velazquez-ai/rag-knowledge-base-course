from __future__ import annotations

from exercises.s03.solution import RankedItem, rrf_fuse


def test_rrf_uses_positions_and_expected_order() -> None:
    dense = [RankedItem("a", 0.91), RankedItem("b", 0.88), RankedItem("c", 0.72)]
    lexical = [RankedItem("c", 17.2), RankedItem("b", 9.4), RankedItem("d", 8.0)]

    fused = rrf_fuse([dense, lexical], k=60, limit=4)

    assert [item.item_id for item in fused] == ["c", "b", "a", "d"]
    assert fused[0].ranks == (3, 1)
    assert fused[0].raw_scores == (0.72, 17.2)


def test_rrf_deduplicates_each_channel_and_bounds_shortlist() -> None:
    dense = [RankedItem("a", 0.9), RankedItem("a", 0.1), RankedItem("b", 0.8)]
    lexical = [RankedItem("b", 20.0), RankedItem("c", 10.0)]

    fused = rrf_fuse([dense, lexical], limit=2)

    assert len(fused) == 2
    assert [item.item_id for item in fused] == ["b", "a"]
    assert fused[1].ranks == (1, None)
    assert dense[0].raw_score == 0.9
    assert lexical[0].raw_score == 20.0


def test_rrf_rejects_invalid_configuration() -> None:
    try:
        rrf_fuse([], k=0)
    except ValueError as exc:
        assert "positivo" in str(exc)
    else:
        raise AssertionError("k=0 debía fallar")
