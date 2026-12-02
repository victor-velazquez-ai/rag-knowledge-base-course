from exercises.s07.solution import run_ambiguous_fixture


def test_ambiguous_route_has_one_correction() -> None:
    result = run_ambiguous_fixture()
    assert result["corrections"] <= 1
    assert result["status"] == "answered"


def test_snapshot_contains_only_closed_nodes() -> None:
    result = run_ambiguous_fixture()
    assert result["trace"] == [
        "grade:ambiguous",
        "rewrite",
        "grade:relevant",
        "answer",
    ]
    assert all("web" not in node for node in result["trace"])


def test_final_state_is_valid() -> None:
    assert run_ambiguous_fixture()["status"] in {"answered", "not_in_documents"}
