"""CRAG cerrado: evaluar, corregir una vez o abstenerse, sin nodo web."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

Grade = Literal["relevant", "ambiguous", "irrelevant"]
Grader = Callable[[str, Sequence[str]], Grade]
Rewriter = Callable[[str], str]
Retriever = Callable[[str], Sequence[str]]
Answerer = Callable[[str, Sequence[str]], str]


class CragState(TypedDict, total=False):
    question: str
    query: str
    evidence: list[str]
    grade: Grade
    corrections: int
    trace: list[str]
    status: str
    answer: str


def build_closed_crag(
    grader: Grader,
    rewriter: Rewriter,
    retriever: Retriever,
    *,
    answerer: Answerer | None = None,
):
    """Compila un StateGraph finito con cero dependencias de web search."""

    def grade_node(state: CragState) -> CragState:
        grade = grader(state["query"], state.get("evidence", []))
        if grade not in {"relevant", "ambiguous", "irrelevant"}:
            raise ValueError(f"Grado CRAG inválido: {grade}")
        return {"grade": grade, "trace": [*state.get("trace", []), f"grade:{grade}"]}

    def route(state: CragState) -> str:
        if state["grade"] == "relevant":
            return "answer"
        if state["grade"] == "ambiguous" and state.get("corrections", 0) == 0:
            return "rewrite"
        return "abstain"

    def rewrite_node(state: CragState) -> CragState:
        if state.get("corrections", 0) >= 1:
            raise AssertionError("CRAG intentó más de una corrección.")
        rewritten = rewriter(state["query"])
        return {
            "query": rewritten,
            "evidence": list(retriever(rewritten)),
            "corrections": 1,
            "trace": [*state.get("trace", []), "rewrite"],
        }

    def answer_node(state: CragState) -> CragState:
        answer = (
            answerer(state["question"], state.get("evidence", []))
            if answerer
            else "Respuesta respaldada por evidencia interna."
        )
        return {
            "status": "answered",
            "answer": answer,
            "trace": [*state.get("trace", []), "answer"],
        }

    def abstain_node(state: CragState) -> CragState:
        return {
            "status": "not_in_documents",
            "answer": "No está respaldado por los documentos internos.",
            "trace": [*state.get("trace", []), "abstain"],
        }

    graph = StateGraph(CragState)
    graph.add_node("grade", grade_node)
    graph.add_node("rewrite", rewrite_node)
    graph.add_node("answer", answer_node)
    graph.add_node("abstain", abstain_node)
    graph.add_edge(START, "grade")
    graph.add_conditional_edges(
        "grade", route, {"answer": "answer", "rewrite": "rewrite", "abstain": "abstain"}
    )
    graph.add_edge("rewrite", "grade")
    graph.add_edge("answer", END)
    graph.add_edge("abstain", END)
    return graph.compile(name="closed-crag")


def run_closed_crag(
    graph,
    *,
    question: str,
    evidence: Sequence[str],
) -> CragState:
    result = graph.invoke(
        {
            "question": question,
            "query": question,
            "evidence": list(evidence),
            "corrections": 0,
            "trace": [],
        }
    )
    if int(result.get("corrections", 0)) > 1:
        raise AssertionError("El contador de corrección excedió uno.")
    return result


def run_crag(
    question: str,
    evidence: Sequence[str],
    *,
    grader: Grader,
    rewriter: Rewriter,
    retriever: Retriever,
    answerer: Answerer | None = None,
) -> CragState:
    """Atajo usado por el ejercicio: compila e invoca el grafo cerrado."""
    graph = build_closed_crag(grader, rewriter, retriever, answerer=answerer)
    return run_closed_crag(graph, question=question, evidence=evidence)
