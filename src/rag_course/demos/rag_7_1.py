"""rag-7-1: CRAG cerrado, tres rutas y una corrección sobre PostgreSQL."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import psycopg

from rag_course.budget import CachedChatResult, budgeted_openai_chat
from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT
from rag_course.db import database_url, server_info
from rag_course.generation.demo_support import emit_capture
from rag_course.graphs.crag import Grade, build_closed_crag, run_closed_crag

from ._group3_postgres import (
    DatabaseHit,
    dense_authorized,
    evaluate_postgres_rankings,
    fts_authorized,
    hits_json,
    load_frozen_questions,
    load_query_vectors,
    raw_psycopg_uri,
    rrf_database_hits,
)

LESSON_ID = "rag-7-1"
REJECTED_AMBIGUOUS_REQUEST_HASH = "d8666ab9f9b7adcda67f796cf632fd268b94345d336f031bc08a80cc7f4c4f5c"
REJECTED_CORRECTION_HASHES = (
    "f9a4e296788b6bf8ac5db617fd17dfe09afa819afb2e0e712983ddbf1357496f",
    "41b5e676dd54814dd1dec3ad86876496e397bb48e7bc9d23d9567eaaa23ea66b",
    "73d45e5fb28f1d0978de0e4d38fd63da700a486272a02b251ea80e5044fbcf94",
)


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return str(content.get("text") or content.get("content") or json.dumps(content))
    if isinstance(content, list):
        return "\n".join(_text(item) for item in content)
    return str(content)


class OpenAICragPolicy:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.rewrite_clues: list[str] = []

    def _call(self, messages: list[dict[str, str]], *, max_tokens: int) -> str:
        result = budgeted_openai_chat(
            messages,
            lesson_id=LESSON_ID,
            max_output_tokens=max_tokens,
            lesson_cap_usd=0.04,
        )
        self.calls.append(_call_record(result))
        return _text(result.content).strip()

    def grade(self, query: str, evidence: list[str]) -> Grade:
        listing = "\n".join(f"[{index}] {item}" for index, item in enumerate(evidence, 1))
        messages = [
            {
                "role": "system",
                "content": (
                    "Grade only whether the supplied internal evidence answers the query. "
                    "Return exactly one word: relevant when it fully answers; ambiguous when it "
                    "is related but incomplete; irrelevant when it does not answer."
                ),
            },
            {"role": "user", "content": f"Query: {query}\nEvidence:\n{listing}"},
        ]
        answer = self._call(messages, max_tokens=16).casefold()
        labels = re.findall(r"\b(relevant|ambiguous|irrelevant)\b", answer)
        if not labels:
            raise ValueError(f"El grader no devolvió una etiqueta válida: {answer!r}")
        label = labels[-1]
        if label == "ambiguous":
            self.rewrite_clues = list(evidence)
        return label  # type: ignore[return-value]

    def rewrite(self, query: str) -> str:
        clues = "\n".join(self.rewrite_clues)
        messages = [
            {
                "role": "system",
                "content": (
                    "Rewrite the question once as a precise internal-policy search query. "
                    "Use identifiers or policy codes from the incomplete evidence when present. "
                    "Preserve intent. Return only the rewritten query, no explanation."
                ),
            },
            {
                "role": "user",
                "content": f"Question: {query}\nIncomplete evidence:\n{clues}",
            },
        ]
        rewritten = self._call(messages, max_tokens=48).splitlines()[0].strip()
        if not rewritten:
            raise ValueError("La reescritura quedó vacía.")
        return rewritten


class OfflineCragPolicy:
    """Fake programado solo para tests/smoke; la captura usa OpenAI."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.ambiguous_query = ""
        self.irrelevant_query = ""
        self.rewritten_query = ""

    def configure(self, *, ambiguous_query: str, irrelevant_query: str, rewrite: str) -> None:
        self.ambiguous_query = ambiguous_query
        self.irrelevant_query = irrelevant_query
        self.rewritten_query = rewrite

    def grade(self, query: str, _evidence: list[str]) -> Grade:
        if query == self.irrelevant_query:
            return "irrelevant"
        if query == self.ambiguous_query:
            return "ambiguous"
        return "relevant"

    def rewrite(self, _query: str) -> str:
        return self.rewritten_query


def _call_record(result: CachedChatResult) -> dict[str, Any]:
    return {
        "request_hash": result.request_hash,
        "cache_hit": result.cache_hit,
        "model_id": result.model_id,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "cost_usd": result.cost_usd,
    }


def _scenario_questions():
    questions = load_frozen_questions()
    relevant = next(
        question
        for question in questions
        if question.expected_status == "answered"
        and any(
            token in question.category.casefold()
            for token in ("exact", "code", "form", "identifier")
        )
    )
    ambiguous = next(
        question
        for question in questions
        if question.expected_status == "answered"
        and any(
            token in question.category.casefold()
            for token in ("ambiguous", "underspecified", "rewrite")
        )
        and question.query_id != relevant.query_id
    )
    irrelevant = next(
        question for question in questions if question.expected_status == "not_in_documents"
    )
    return relevant, ambiguous, irrelevant


def _initial_rankings(connection, question, vector) -> list[DatabaseHit]:
    dense = dense_authorized(connection, question.model_dump(), vector, limit=10)
    lexical = fts_authorized(connection, question.model_dump(), limit=10)
    return rrf_database_hits([dense, lexical], limit=10)


def _partial_ambiguous_evidence(hits: list[DatabaseHit]) -> DatabaseHit:
    """Usa el pasaje relacionado de devolución, no el FAQ que ya revela el checklist."""
    try:
        return next(hit for hit in hits if hit.document_id == "NSH-HR-240")
    except StopIteration as exc:
        raise AssertionError("Falta el pasaje parcial NSH-HR-240 en el top 10 congelado.") from exc


def _cached_call(request_hash: str) -> dict[str, Any] | None:
    cache_path = ARTIFACTS_ROOT / "request-cache" / "chat" / f"{request_hash}.json"
    if not cache_path.exists():
        return None
    return json.loads(cache_path.read_text(encoding="utf-8"))


def _call_from_cache(cached: dict[str, Any]) -> dict[str, Any]:
    return {
        key: cached[key]
        for key in (
            "request_hash",
            "cache_hit",
            "model_id",
            "input_tokens",
            "output_tokens",
            "cost_usd",
        )
    }


def _rejected_attempts(
    question,
    rankings: list[dict[str, Any]],
    connection_url: str,
) -> list[dict[str, Any]]:
    """Conserva las dos corridas previas y la razón observable de cada cambio."""
    first = _cached_call(REJECTED_AMBIGUOUS_REQUEST_HASH)
    correction_calls = [_cached_call(item) for item in REJECTED_CORRECTION_HASHES]
    if first is None or any(item is None for item in correction_calls):
        return []
    grade, rewrite, corrected_grade = correction_calls
    assert grade is not None and rewrite is not None and corrected_grade is not None
    rewrite_text = _text(rewrite["content"]).strip()
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        prior_corrected = fts_authorized(
            connection,
            question.model_dump(),
            query=rewrite_text,
            limit=10,
        )
    partial = next(item for item in rankings if item["document_id"] == "NSH-HR-240")
    return [
        {
            "attempt": 1,
            "query_id": question.query_id,
            "question": question.question,
            "initial_evidence": rankings[:1],
            "observed_grade": _text(first["content"]).strip(),
            "calls": [_call_from_cache(first)],
            "decision": (
                "El FAQ ya nombraba IT-OFF-5 y por tanto no era evidencia incompleta. "
                "La siguiente corrida usa NSH-HR-240, relacionado con la devolución pero sin "
                "identificar el checklist; no cambia la consulta ni el ranking evaluado."
            ),
        },
        {
            "attempt": 2,
            "query_id": question.query_id,
            "initial_evidence": [partial],
            "observed_initial_grade": _text(grade["content"]).strip(),
            "rewrite": rewrite_text,
            "corrected_rankings": hits_json(prior_corrected),
            "corrected_context_ids": [hit.chunk_id for hit in prior_corrected[:5]],
            "observed_corrected_grade": _text(corrected_grade["content"]).strip(),
            "calls": [
                _call_from_cache(grade),
                _call_from_cache(rewrite),
                _call_from_cache(corrected_grade),
            ],
            "decision": (
                "La reescritura sin las pistas del pasaje confundió employee leaves con leave "
                "request. La corrida final entrega al rewriter la evidencia incompleta y conserva "
                "los diez resultados autorizados para la segunda evaluación."
            ),
        },
    ]


def run_routes(
    policy: OpenAICragPolicy | OfflineCragPolicy,
    connection_url: str,
) -> tuple[list[dict[str, Any]], list[str], dict[str, list[DatabaseHit]], dict[str, Any]]:
    relevant, ambiguous, irrelevant = _scenario_questions()
    questions = [relevant, ambiguous, irrelevant]
    vectors = load_query_vectors()
    initial: dict[str, list[DatabaseHit]] = {}
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        for question in questions:
            initial[question.query_id] = _initial_rankings(
                connection,
                question,
                vectors[question.query_id],
            )

    if isinstance(policy, OfflineCragPolicy):
        target = (
            ambiguous.gold_document_ids[0] if ambiguous.gold_document_ids else "internal policy"
        )
        policy.configure(
            ambiguous_query=ambiguous.question,
            irrelevant_query=irrelevant.question,
            rewrite=f"{target} {ambiguous.question}",
        )

    partial_hit = _partial_ambiguous_evidence(initial[ambiguous.query_id])
    scenarios = [
        ("relevant", relevant, initial[relevant.query_id][:3]),
        ("ambiguous", ambiguous, [partial_hit]),
        ("irrelevant", irrelevant, initial[irrelevant.query_id][:1]),
    ]
    routes = []
    nodes: set[str] = set()
    final_rankings: dict[str, list[DatabaseHit]] = {}
    for name, question, evidence_hits in scenarios:
        corrected: list[DatabaseHit] = []

        def retrieve(
            rewritten: str,
            *,
            current_question=question,
            current_corrected=corrected,
        ) -> list[str]:
            with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
                current_corrected.extend(
                    fts_authorized(
                        connection,
                        current_question.model_dump(),
                        query=rewritten,
                        limit=10,
                    )
                )
            return [hit.page_content for hit in current_corrected]

        graph = build_closed_crag(policy.grade, policy.rewrite, retrieve)
        result = run_closed_crag(
            graph,
            question=question.question,
            evidence=[hit.page_content for hit in evidence_hits],
        )
        nodes.update(graph.get_graph().nodes)
        ranking = corrected if result["corrections"] else initial[question.query_id]
        final_rankings[question.query_id] = ranking
        routes.append(
            {
                "scenario": name,
                "query_id": question.query_id,
                "question": question.question,
                "initial_rankings": hits_json(initial[question.query_id]),
                "initial_evidence_ids": [hit.chunk_id for hit in evidence_hits],
                "corrected_rankings": hits_json(corrected),
                "corrected_evidence_ids": [hit.chunk_id for hit in corrected],
                "final_query": result["query"],
                "status": result["status"],
                "corrections": result["corrections"],
                "trace": result["trace"],
            }
        )
    statuses = {route["query_id"]: str(route["status"]) for route in routes}
    report = evaluate_postgres_rankings(
        questions,
        final_rankings,
        statuses=statuses,
    )
    return routes, sorted(nodes), final_rankings, report


def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    policy = OfflineCragPolicy() if args.offline else OpenAICragPolicy()
    connection_url = database_url()
    routes, nodes, _rankings, eval_report = run_routes(policy, connection_url)
    route_by_name = {route["scenario"]: route for route in routes}
    if route_by_name["relevant"]["status"] != "answered":
        raise AssertionError("La ruta relevant no respondió.")
    if route_by_name["ambiguous"]["corrections"] != 1:
        raise AssertionError("La ruta ambiguous no hizo exactamente una corrección.")
    rewrite_rescued = route_by_name["ambiguous"]["status"] == "answered"
    if route_by_name["irrelevant"]["status"] != "not_in_documents":
        raise AssertionError("La ruta irrelevant no se abstuvo.")
    if "web" in nodes or max(int(route["corrections"]) for route in routes) > 1:
        raise AssertionError("El grafo violó el límite cerrado de corrección.")

    calls = list(policy.calls)
    cost = round(sum(float(call["cost_usd"]) for call in calls), 10)
    model_id = calls[-1]["model_id"] if calls else "deterministic-fake"
    aggregates = eval_report["aggregates"]
    database = server_info()
    _relevant, ambiguous_question, _irrelevant = _scenario_questions()
    rejected = (
        []
        if args.offline
        else _rejected_attempts(
            ambiguous_question,
            route_by_name["ambiguous"]["initial_rankings"],
            connection_url,
        )
    )
    rejected_cost = sum(
        float(call["cost_usd"]) for attempt in rejected for call in attempt["calls"]
    )
    lines = [
        ("bold", "rag-7-1 · CRAG cerrado sobre PostgreSQL"),
        ("green", f"relevant  -> {route_by_name['relevant']['trace']}"),
        ("yellow", f"ambiguous -> {route_by_name['ambiguous']['trace']}"),
        (
            "yellow" if not rewrite_rescued else "green",
            f"la reescritura {'rescató' if rewrite_rescued else 'no rescató'} la consulta",
        ),
        ("cyan", f"irrelevant -> {route_by_name['irrelevant']['trace']}"),
        (None, f"correcciones máximas: {max(route['corrections'] for route in routes)}"),
        (None, "nodo web: ausente"),
        (
            None,
            f"chunk recall@5: {aggregates['recall_at_5']:.3f} · "
            f"MRR@10: {aggregates['mrr_at_10']:.3f} "
            f"(n={aggregates['recall_at_5_n']})",
        ),
        (
            None,
            f"abstention_accuracy: {aggregates['abstention_accuracy']:.3f} "
            f"(n={aggregates['abstention_accuracy_n']})",
        ),
        (None, f"llamadas OpenAI: {len(calls)} · costo ledger: USD {cost:.8f}"),
    ]
    if rejected:
        lines.insert(
            4,
            (
                "yellow",
                "dos intentos previos conservados: evidencia completa y reescritura sin pistas",
            ),
        )
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={
            "crag-routes.json": routes,
            "eval.json": eval_report,
            "openai-calls.json": calls,
            "rejected-crag-attempts.json": rejected,
            "graph-snapshot.json": {"nodes": nodes, "closed": "web" not in nodes},
        },
        key_values={
            "backend": "postgres-pgvector-fts-rrf",
            "routes_captured": len(routes),
            "max_corrections": max(route["corrections"] for route in routes),
            "rewrite_rescued": rewrite_rescued,
            "web_node_present": "web" in nodes,
            "chunk_recall_at_5": aggregates["recall_at_5"],
            "chunk_recall_at_5_n": aggregates["recall_at_5_n"],
            "chunk_mrr_at_10": aggregates["mrr_at_10"],
            "chunk_mrr_at_10_n": aggregates["mrr_at_10_n"],
            "abstention_accuracy": aggregates["abstention_accuracy"],
            "abstention_accuracy_n": aggregates["abstention_accuracy_n"],
            "openai_calls": len(calls),
            "openai_cost_usd": cost,
            "prior_rejected_attempt_shown": rejected is not None,
            "prior_rejected_cost_usd": rejected_cost,
        },
        duration_seconds=time.perf_counter() - started,
        provider="none" if args.offline else "openai",
        model_id=model_id,
        run_extra={
            "database": database,
            "openai_lesson_cap_usd": 0.04,
            "closed_crag_variant": True,
        },
        mirror=not args.offline,
    )


if __name__ == "__main__":
    main()
