"""rag-7-1: CRAG cerrado con tres rutas y una sola corrección."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from rag_course.budget import CachedChatResult, budgeted_openai_chat
from rag_course.cli import demo_parser
from rag_course.generation.demo_support import emit_capture
from rag_course.graphs.crag import Grade, build_closed_crag, run_closed_crag
from rag_course.security.corpus_view import chunks_for_document, load_chunks

LESSON_ID = "rag-7-1"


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
        return labels[-1]  # type: ignore[return-value]

    def rewrite(self, query: str) -> str:
        messages = [
            {
                "role": "system",
                "content": (
                    "Rewrite the question once as a precise internal-policy search query. "
                    "Preserve intent. Return only the rewritten query, no explanation."
                ),
            },
            {"role": "user", "content": query},
        ]
        rewritten = self._call(messages, max_tokens=48).splitlines()[0].strip()
        if not rewritten:
            raise ValueError("La reescritura quedó vacía.")
        return rewritten


class OfflineCragPolicy:
    """Fake explícito para tests/smoke; las capturas editoriales usan OpenAI."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def grade(self, query: str, evidence: list[str]) -> Grade:
        joined = " ".join(evidence).casefold()
        if "pto" in query.casefold() and "pto" not in joined:
            return "irrelevant"
        if "nsh-it-520-r4" in joined or "unused pto carries over up to five days" in joined:
            return "relevant"
        if "outside this policy and is restricted under nsh-it-520" in joined:
            return "ambiguous"
        return "irrelevant"

    def rewrite(self, _query: str) -> str:
        return "NSH-IT-520 service account recovery escalation"


def _call_record(result: CachedChatResult) -> dict[str, Any]:
    return {
        "request_hash": result.request_hash,
        "cache_hit": result.cache_hit,
        "model_id": result.model_id,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "cost_usd": result.cost_usd,
    }


def run_routes(
    policy: OpenAICragPolicy | OfflineCragPolicy,
) -> tuple[list[dict[str, Any]], list[str]]:
    chunks, _chunk_path = load_chunks()
    hr = chunks_for_document(chunks, "NSH-HR-101", tenant_id="northstar-health")
    access = chunks_for_document(chunks, "NSH-IT-220", tenant_id="northstar-health")
    recovery = chunks_for_document(chunks, "NSH-IT-520", tenant_id="northstar-health")
    pto = next(item for item in hr if "Unused PTO carries over" in item["page_content"])
    cross_reference = next(item for item in access if "outside this policy" in item["page_content"])
    recovery_code = next(item for item in recovery if "NSH-IT-520-R4" in item["page_content"])
    scenarios = [
        {
            "name": "relevant",
            "question": "How many unused PTO days may a Northstar employee carry over?",
            "evidence": [pto["page_content"]],
            "evidence_ids": [pto["metadata"]["chunk_id"]],
        },
        {
            "name": "ambiguous",
            "question": "Which workflow code is used for service account recovery?",
            "evidence": [cross_reference["page_content"]],
            "evidence_ids": [cross_reference["metadata"]["chunk_id"]],
        },
        {
            "name": "irrelevant",
            "question": "How much PTO may an employee carry over?",
            "evidence": [recovery_code["page_content"]],
            "evidence_ids": [recovery_code["metadata"]["chunk_id"]],
        },
    ]

    def retrieve(_query: str) -> list[str]:
        return [recovery_code["page_content"]]

    graph = build_closed_crag(policy.grade, policy.rewrite, retrieve)
    routes = []
    for scenario in scenarios:
        result = run_closed_crag(
            graph,
            question=str(scenario["question"]),
            evidence=list(scenario["evidence"]),
        )
        routes.append(
            {
                "scenario": scenario["name"],
                "question": scenario["question"],
                "initial_evidence": scenario["evidence"],
                "initial_evidence_ids": scenario["evidence_ids"],
                "corrected_evidence_ids": (
                    [recovery_code["metadata"]["chunk_id"]] if result["corrections"] else []
                ),
                "final_query": result["query"],
                "status": result["status"],
                "corrections": result["corrections"],
                "trace": result["trace"],
            }
        )
    return routes, list(graph.get_graph().nodes)


def main() -> None:
    parser = demo_parser(LESSON_ID)
    args = parser.parse_args()
    started = time.perf_counter()
    policy = OfflineCragPolicy() if args.offline else OpenAICragPolicy()
    routes, nodes = run_routes(policy)
    route_by_name = {route["scenario"]: route for route in routes}
    if route_by_name["relevant"]["status"] != "answered":
        raise AssertionError("La ruta relevant no respondió.")
    if route_by_name["ambiguous"]["corrections"] != 1:
        raise AssertionError("La ruta ambiguous no hizo exactamente una corrección.")
    if route_by_name["irrelevant"]["status"] != "not_in_documents":
        raise AssertionError("La ruta irrelevant no se abstuvo.")
    if "web" in nodes or max(int(route["corrections"]) for route in routes) > 1:
        raise AssertionError("El grafo violó el límite cerrado de corrección.")

    calls = list(policy.calls)
    cost = round(sum(float(call["cost_usd"]) for call in calls), 10)
    model_id = calls[-1]["model_id"] if calls else "deterministic-fake"
    lines = [
        ("bold", "rag-7-1 · CRAG cerrado"),
        ("green", f"relevant  -> {route_by_name['relevant']['trace']}"),
        ("yellow", f"ambiguous -> {route_by_name['ambiguous']['trace']}"),
        ("cyan", f"irrelevant -> {route_by_name['irrelevant']['trace']}"),
        (None, f"correcciones máximas: {max(route['corrections'] for route in routes)}"),
        (None, "nodo web: ausente"),
        (None, f"llamadas OpenAI: {len(calls)} · costo ledger: US${cost:.8f}"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={
            "crag-routes.json": routes,
            "openai-calls.json": calls,
            "graph-snapshot.json": {"nodes": nodes, "closed": "web" not in nodes},
        },
        key_values={
            "routes_captured": len(routes),
            "max_corrections": max(route["corrections"] for route in routes),
            "web_node_present": "web" in nodes,
            "openai_calls": len(calls),
            "openai_cost_usd": cost,
        },
        duration_seconds=time.perf_counter() - started,
        provider="none" if args.offline else "openai",
        model_id=model_id,
        run_extra={"openai_lesson_cap_usd": 0.04, "closed_crag_variant": True},
        mirror=not args.offline,
    )


if __name__ == "__main__":
    main()
