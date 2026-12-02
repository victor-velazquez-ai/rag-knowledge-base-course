from __future__ import annotations

from rag_course.graphs.crag import Grade, build_closed_crag, run_closed_crag


def grader(_: str, evidence: list[str]) -> Grade:
    if evidence == ["strong"]:
        return "relevant"
    if evidence == ["unclear"]:
        return "ambiguous"
    return "irrelevant"


def run(evidence: list[str]):
    graph = build_closed_crag(
        grader,
        lambda _: "precise query",
        lambda _: ["strong"],
        answerer=lambda _q, _docs: "answer",
    )
    return run_closed_crag(graph, question="question", evidence=evidence)


def test_closed_crag_relevant_answers_directly() -> None:
    result = run(["strong"])
    assert result["status"] == "answered"
    assert result["corrections"] == 0
    assert result["trace"] == ["grade:relevant", "answer"]


def test_closed_crag_ambiguous_rewrites_once() -> None:
    result = run(["unclear"])
    assert result["status"] == "answered"
    assert result["corrections"] == 1
    assert result["trace"] == ["grade:ambiguous", "rewrite", "grade:relevant", "answer"]


def test_closed_crag_repeated_ambiguity_stops_after_one_correction() -> None:
    graph = build_closed_crag(
        lambda _q, _e: "ambiguous",
        lambda q: q,
        lambda _q: ["still unclear"],
        answerer=lambda _q, _e: "must not run",
    )
    result = run_closed_crag(graph, question="question", evidence=["unclear"])
    assert result["status"] == "not_in_documents"
    assert result["corrections"] == 1
    assert result["trace"][-1] == "abstain"


def test_closed_crag_has_no_web_node() -> None:
    for evidence in (["strong"], ["unclear"], []):
        assert all("web" not in step for step in run(list(evidence))["trace"])
