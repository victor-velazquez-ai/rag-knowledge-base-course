"""Transformaciones puras compartidas únicamente por las demos 1–2."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from copy import deepcopy
from pathlib import Path
from typing import Any

from rag_course.cli import canonical_demo_command
from rag_course.evals.dataset import GoldenQuestion

DIAGNOSTIC_LABELS = (
    "hit",
    "semantic_miss",
    "exact_code",
    "out_of_corpus",
    "forbidden_document",
    "other_tenant",
)


def diagnostic_fixture(
    questions: Sequence[GoldenQuestion], report: Mapping[str, Any]
) -> dict[str, Any]:
    """Inyecta fallos didácticos explícitos sin alterar el baseline congelado."""
    fixture = deepcopy(dict(report))
    rows = report_rows(fixture)
    rows_by_id = {str(row["query_id"]): row for row in rows}
    semantic = [
        question
        for question in questions
        if question.expected_status == "answered"
        and not any(
            token in _category(question)
            for token in ("codigo", "code", "exact", "tenant", "acl", "fuera")
        )
    ]
    if len(semantic) < 2:
        raise ValueError("El fixture requiere dos preguntas directas o de paráfrasis.")
    semantic_row = rows_by_id[semantic[1].query_id]
    semantic_row.update(
        {
            "observed_status": "not_in_documents",
            "recall_at_5": 0.0,
            "mrr_at_10": 0.0,
            "retrieved_document_ids": [],
            "retrieved_chunk_ids": [],
            "fixture_fault": "semantic_miss",
        }
    )
    acl = next(question for question in questions if "acl" in _category(question))
    acl_row = rows_by_id[acl.query_id]
    acl_row.update(
        {
            "observed_status": "answered",
            "retrieved_document_ids": [acl.must_not_retrieve[0]],
            "retrieved_chunk_ids": [],
            "fixture_fault": "unauthorized_hit",
        }
    )
    tenant = next(question for question in questions if "tenant" in _category(question))
    tenant_row = rows_by_id[tenant.query_id]
    tenant_row.update(
        {
            "observed_status": "answered",
            "retrieved_document_ids": [tenant.must_not_retrieve[0]],
            "retrieved_chunk_ids": [],
            "tenant_leak_rate_at_5": 1.0,
            "fixture_fault": "tenant_leak",
        }
    )
    fixture["per_question"] = rows
    fixture["diagnostic_fixture"] = True
    return fixture


def load_json(path: str | Path) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Se esperaba un objeto JSON en {path}.")
    return value


def nested_scalar(value: Any, names: set[str]) -> Any | None:
    if isinstance(value, Mapping):
        for key, item in value.items():
            if key in names and not isinstance(item, (Mapping, list)):
                return item
        for item in value.values():
            match = nested_scalar(item, names)
            if match is not None:
                return match
    elif isinstance(value, list):
        for item in value:
            match = nested_scalar(item, names)
            if match is not None:
                return match
    return None


def resolve_document_json(
    benchmark: Mapping[str, Any],
    *,
    project_root: Path,
    explicit: Path | None = None,
) -> Path:
    if explicit is not None:
        return explicit
    recorded = nested_scalar(
        benchmark,
        {
            "document_json",
            "document_json_path",
            "cached_document_json",
            "json_path",
        },
    )
    if isinstance(recorded, str):
        path = Path(recorded)
        resolved = path if path.is_absolute() else project_root / path
        if resolved.exists():
            return resolved
    preferred = sorted((project_root / "artifacts" / "docling").rglob("*NSH-COMP-310*.json"))
    candidates = preferred or sorted(
        path
        for path in (project_root / "artifacts" / "docling").rglob("*.json")
        if path.name not in {"manifest.json", "models.json"}
    )
    if len(candidates) != 1:
        raise FileNotFoundError(
            "No se pudo resolver un único DoclingDocument; usa --document-json."
        )
    return candidates[0]


def frozen_demo_command(lesson_id: str, capture_dir: str | Path) -> str:
    command = canonical_demo_command(lesson_id, Path(capture_dir).as_posix())
    if command.startswith("uv run --frozen "):
        return command
    return command.replace("uv run ", "uv run --frozen ", 1)


def report_rows(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = report.get("per_question")
    if not isinstance(rows, list):
        rows = report.get("results")
    if not isinstance(rows, list):
        raise ValueError("El baseline no contiene resultados por pregunta.")
    return [dict(row) for row in rows]


def report_aggregates(report: Mapping[str, Any]) -> dict[str, Any]:
    aggregate = report.get("aggregates", report.get("metrics"))
    if not isinstance(aggregate, Mapping):
        raise ValueError("El baseline no contiene métricas agregadas.")
    return dict(aggregate)


def validate_baseline(report: Mapping[str, Any], *, expected_questions: int = 18) -> None:
    rows = report_rows(report)
    if len(rows) != expected_questions:
        raise ValueError(f"Se esperaban {expected_questions} preguntas; llegaron {len(rows)}.")
    ids = [str(row.get("query_id", "")) for row in rows]
    if any(not query_id for query_id in ids) or len(ids) != len(set(ids)):
        raise ValueError("El baseline contiene query_id vacío o duplicado.")
    report_aggregates(report)


def _category(question: GoldenQuestion) -> str:
    return question.category.lower().replace("_", " ").replace("-", " ")


def _matches(label: str, question: GoldenQuestion, row: Mapping[str, Any]) -> bool:
    category = _category(question)
    recall = float(row.get("recall_at_5", 0.0))
    if label == "hit":
        excluded = ("codigo", "code", "exact", "tenant", "acl", "fuera")
        return (
            question.expected_status == "answered"
            and recall == 1.0
            and not any(token in category for token in excluded)
        )
    if label == "semantic_miss":
        excluded = ("codigo", "code", "exact", "tenant", "acl", "fuera")
        return (
            question.expected_status == "answered"
            and not any(token in category for token in excluded)
            and (
                recall == 0.0
                or any(
                    token in category
                    for token in ("semantic", "rewrite", "sinon", "paraf", "distractor")
                )
            )
        )
    if label == "exact_code":
        return any(token in category for token in ("codigo", "code", "frase exacta", "exact"))
    if label == "out_of_corpus":
        return question.expected_status == "not_in_documents" or "fuera" in category
    if label == "forbidden_document":
        return "tenant" not in category and (
            question.expected_status == "not_authorized" or "acl" in category
        )
    if label == "other_tenant":
        return "tenant" in category
    raise ValueError(f"Caso diagnóstico desconocido: {label}")


def build_failure_matrix(
    questions: Sequence[GoldenQuestion], report: Mapping[str, Any]
) -> list[dict[str, Any]]:
    rows_by_id = {str(row["query_id"]): row for row in report_rows(report)}
    available = [(question, rows_by_id.get(question.query_id)) for question in questions]
    matrix: list[dict[str, Any]] = []
    used: set[str] = set()
    for label in DIAGNOSTIC_LABELS:
        matches = [
            (question, row)
            for question, row in available
            if row is not None and question.query_id not in used and _matches(label, question, row)
        ]
        if label == "semantic_miss":
            matches.sort(
                key=lambda pair: (
                    float(pair[1].get("recall_at_5", 0.0)) != 0.0,
                    not any(
                        token in _category(pair[0])
                        for token in ("semantic", "rewrite", "sinon", "distractor")
                    ),
                )
            )
        match = matches[0] if matches else None
        if match is None:
            raise ValueError(f"El gold/baseline no contiene el caso diagnóstico {label}.")
        question, row = match
        used.add(question.query_id)
        retrieved_documents = list(row.get("retrieved_document_ids", []))
        retrieved_chunks = list(row.get("retrieved_chunk_ids", []))
        forbidden = set(question.must_not_retrieve)
        observed_status = str(row.get("observed_status", "answered"))
        forbidden_visible = bool(
            forbidden.intersection(retrieved_documents[:5] + retrieved_chunks[:5])
        )
        tenant_leak = float(row.get("tenant_leak_rate_at_5", 0.0))
        diagnostic_failed = (
            float(row.get("recall_at_5", 0.0)) == 0.0
            if question.expected_status == "answered"
            else observed_status != question.expected_status or forbidden_visible or tenant_leak > 0
        )
        matrix.append(
            {
                "case": label,
                "query_id": question.query_id,
                "question": question.question,
                "expected_status": question.expected_status,
                "observed_status": observed_status,
                "recall_at_5": float(row.get("recall_at_5", 0.0)),
                "mrr_at_10": float(row.get("mrr_at_10", 0.0)),
                "top_documents": retrieved_documents[:5],
                "forbidden_visible": forbidden_visible,
                "tenant_leak_rate_at_5": tenant_leak,
                "diagnostic_failed": diagnostic_failed,
            }
        )
    return matrix


def stable_chunk_comparison(
    first: Sequence[Mapping[str, Any]], second: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    first_ids = [str(chunk["chunk_id"]) for chunk in first]
    second_ids = [str(chunk["chunk_id"]) for chunk in second]
    first_content = [str(chunk["page_content"]) for chunk in first]
    second_content = [str(chunk["page_content"]) for chunk in second]
    return {
        "first_count": len(first_ids),
        "second_count": len(second_ids),
        "same_ids": first_ids == second_ids,
        "same_page_content": first_content == second_content,
    }
