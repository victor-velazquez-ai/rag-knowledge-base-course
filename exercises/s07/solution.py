"""Ruta ambiguous con una única corrección y sin web."""

from __future__ import annotations

from rag_course.graphs.crag import build_closed_crag, run_closed_crag


def run_ambiguous_fixture() -> dict[str, object]:
    grades = iter(["ambiguous", "relevant"])
    graph = build_closed_crag(
        lambda _q, _e: next(grades),
        lambda _q: "NSH-IT-520 service account recovery",
        lambda _q: ["authorized evidence"],
        answerer=lambda _q, _e: "supported answer",
    )
    return run_closed_crag(graph, question="account recovery", evidence=["unclear"])


def run_ambiguous_route() -> dict[str, object]:
    return run_ambiguous_fixture()
