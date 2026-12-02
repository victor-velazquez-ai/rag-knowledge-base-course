from __future__ import annotations

from types import SimpleNamespace

from rag_course.demos._group3_postgres import DatabaseHit
from rag_course.demos.rag_7_1 import _partial_ambiguous_evidence
from rag_course.graphs.crag import build_closed_crag, run_closed_crag


def _hit(chunk_id: str, document_id: str) -> DatabaseHit:
    return DatabaseHit(
        chunk_id=chunk_id,
        document_id=document_id,
        tenant_id="northstar-health",
        page_start=1,
        page_end=1,
        revision="2026.1",
        page_content="Authorized policy evidence.",
        allowed_roles=("employee",),
        score=0.5,
        rank=1,
        channel="rrf(pgvector-exact,postgres-fts)",
        metadata={},
    )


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


def test_evidencia_ambigua_prefiere_chunk_no_gold_del_mismo_documento() -> None:
    question = SimpleNamespace(
        gold_chunk_ids=("gold",),
        gold_document_ids=("NSH-HR-240",),
    )
    hits = [
        _hit("other-document", "NSH-IT-225"),
        _hit("partial", "NSH-HR-240"),
        _hit("gold", "NSH-HR-240"),
    ]

    selected = _partial_ambiguous_evidence(question, hits)

    assert selected.chunk_id == "partial"
