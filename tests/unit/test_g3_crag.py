from __future__ import annotations

from rag_course.graphs.crag import build_closed_crag, run_closed_crag


def test_crag_relevant_responde_sin_correccion() -> None:
    graph = build_closed_crag(
        lambda _query, _evidence: "relevant",
        lambda query: query,
        lambda _query: ["evidence"],
    )
    result = run_closed_crag(graph, question="q", evidence=["evidence"])

    assert result["status"] == "answered"
    assert result["corrections"] == 0
    assert result["trace"] == ["grade:relevant", "answer"]


def test_crag_ambiguous_reescribe_solo_una_vez() -> None:
    grades = iter(["ambiguous", "relevant"])
    rewrites: list[str] = []

    def rewrite(query: str) -> str:
        rewrites.append(query)
        return "precise internal term"

    graph = build_closed_crag(
        lambda _query, _evidence: next(grades),
        rewrite,
        lambda query: [f"evidence for {query}"],
    )
    result = run_closed_crag(graph, question="q", evidence=["partial"])

    assert result["status"] == "answered"
    assert result["corrections"] == 1
    assert rewrites == ["q"]
    assert result["trace"].count("rewrite") == 1


def test_crag_irrelevant_se_abstiene_y_no_tiene_web() -> None:
    graph = build_closed_crag(
        lambda _query, _evidence: "irrelevant",
        lambda query: query,
        lambda _query: [],
    )
    result = run_closed_crag(graph, question="q", evidence=["wrong"])
    node_names = set(graph.get_graph().nodes)

    assert result["status"] == "not_in_documents"
    assert result["corrections"] == 0
    assert "web" not in node_names
    assert node_names == {"__start__", "grade", "rewrite", "answer", "abstain", "__end__"}
