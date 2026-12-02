"""Transformaciones puras compartidas únicamente por las demos 1–2."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from rag_course.cli import canonical_demo_command
from rag_course.evals.dataset import GoldenQuestion
from rag_course.manifests import sha256_file

DIAGNOSTIC_LABELS = (
    "hit",
    "chunk_miss",
    "exact_code_miss",
    "out_of_corpus_answered",
    "forbidden_chunk_leak",
    "other_tenant_chunk_leak",
)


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
    document_id: str | None = None,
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
    preferred = (
        sorted((project_root / "artifacts" / "docling").rglob(f"*{document_id}*.json"))
        if document_id
        else []
    )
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


def validate_baseline(
    report: Mapping[str, Any],
    *,
    expected_questions: int | None = None,
    minimum_questions: int = 50,
    maximum_questions: int = 60,
) -> None:
    rows = report_rows(report)
    if expected_questions is not None and len(rows) != expected_questions:
        raise ValueError(f"Se esperaban {expected_questions} preguntas; llegaron {len(rows)}.")
    if expected_questions is None and not minimum_questions <= len(rows) <= maximum_questions:
        raise ValueError(
            f"El eval v2 debe tener entre {minimum_questions} y {maximum_questions} "
            f"preguntas; llegaron {len(rows)}."
        )
    ids = [str(row.get("query_id", "")) for row in rows]
    if any(not query_id for query_id in ids) or len(ids) != len(set(ids)):
        raise ValueError("El baseline contiene query_id vacío o duplicado.")
    report_aggregates(report)


def validate_frozen_hashes(
    report: Mapping[str, Any], *, corpus_manifest: Path, golden: Path
) -> None:
    corpus = load_json(corpus_manifest)
    expected_corpus = corpus.get("corpus_hash")
    expected_eval = sha256_file(golden)
    if not isinstance(expected_corpus, str) or len(expected_corpus) != 64:
        raise ValueError("El manifest no declara un corpus_hash SHA-256 congelado.")
    if report.get("corpus_hash") != expected_corpus:
        raise ValueError("El baseline no corresponde al corpus v2 congelado.")
    if report.get("eval_hash") != expected_eval:
        raise ValueError("El baseline no corresponde al eval v2 congelado.")


def validate_corpus_hash(artifact: Mapping[str, Any], *, corpus_manifest: Path) -> None:
    corpus = load_json(corpus_manifest)
    expected = corpus.get("corpus_hash")
    if not isinstance(expected, str) or len(expected) != 64:
        raise ValueError("El manifest no declara un corpus_hash SHA-256 congelado.")
    if artifact.get("corpus_hash") == expected:
        return
    artifact_pdfs = artifact.get("pdfs")
    if isinstance(artifact_pdfs, list):
        expected_pdfs = {
            str(document["document_id"]): str(document["pdf_sha256"])
            for document in corpus.get("documents", [])
        }
        observed_pdfs = {
            str(document["document_id"]): str(document["pdf_sha256"]) for document in artifact_pdfs
        }
        if observed_pdfs == expected_pdfs:
            return
    raise ValueError("El artefacto no corresponde al corpus v2 congelado.")


def validate_docling_benchmark(benchmark: Mapping[str, Any], *, corpus_manifest: Path) -> None:
    """Vincula cada medición fría al PDF congelado sin alterar el benchmark."""
    corpus = load_json(corpus_manifest)
    expected = {
        str(item["document_id"]): (str(item["pdf_sha256"]), int(item["target_pages"]))
        for item in corpus.get("documents", [])
    }
    entries = benchmark.get("pdfs")
    if not isinstance(entries, list) or len(entries) != len(expected):
        raise ValueError("El benchmark Docling no cubre todo el corpus congelado.")
    observed = {
        str(item.get("document_id")): (
            str(item.get("pdf_sha256")),
            int(item.get("page_count", 0)),
        )
        for item in entries
        if isinstance(item, Mapping)
    }
    if observed != expected:
        raise ValueError("Los PDF/páginas del benchmark no coinciden con el corpus congelado.")


def _category(question: GoldenQuestion) -> str:
    return question.category.lower().replace("_", " ").replace("-", " ")


def _row_metric(row: Mapping[str, Any], name: str, legacy_name: str) -> float:
    value: Any = row.get(name, row.get(legacy_name, 0.0))
    if value is None:
        return 0.0
    if isinstance(value, Mapping):
        value = value.get("value", 0.0)
    return float(value)


def _hits(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    raw = row.get("retrieved_hits", row.get("hits"))
    if isinstance(raw, list):
        return [dict(hit) for hit in raw[:5] if isinstance(hit, Mapping)]
    chunks = list(row.get("retrieved_chunk_ids", []))[:5]
    documents = list(row.get("retrieved_document_ids", []))[:5]
    tenants = list(row.get("retrieved_tenant_ids", []))[:5]
    roles = list(row.get("retrieved_allowed_roles", []))[:5]
    count = max(len(chunks), len(documents), len(tenants), len(roles))
    return [
        {
            "chunk_id": chunks[index] if index < len(chunks) else None,
            "document_id": documents[index] if index < len(documents) else None,
            "tenant_id": (
                tenants[index]
                if index < len(tenants)
                else chunks[index].split(":", 1)[0]
                if index < len(chunks) and ":" in chunks[index]
                else None
            ),
            "allowed_roles": roles[index] if index < len(roles) else None,
        }
        for index in range(count)
    ]


def _leaks(
    question: GoldenQuestion, row: Mapping[str, Any]
) -> tuple[bool, bool, list[dict[str, Any]]]:
    hits = _hits(row)
    must_not = set(question.must_not_retrieve)
    forbidden = any(
        hit.get("chunk_id") in must_not
        or hit.get("document_id") in must_not
        or (
            isinstance(hit.get("allowed_roles"), list) and question.role not in hit["allowed_roles"]
        )
        for hit in hits
    )
    other_tenant = any(
        bool(hit.get("tenant_id")) and hit["tenant_id"] != question.tenant_id for hit in hits
    )
    forbidden = (
        forbidden
        or bool(row.get("unauthorized_visible", False))
        or _row_metric(row, "unauthorized_hit_rate_at_5", "unauthorized_hit_rate_at_5") > 0
    )
    other_tenant = (
        other_tenant
        or bool(row.get("other_tenant_visible", False))
        or _row_metric(row, "tenant_leak_rate_at_5", "tenant_leak_rate_at_5") > 0
    )
    return forbidden, other_tenant, hits


def _matches(label: str, question: GoldenQuestion, row: Mapping[str, Any]) -> bool:
    category = _category(question)
    recall = _row_metric(row, "chunk_recall_at_5", "recall_at_5")
    forbidden, other_tenant, _ = _leaks(question, row)
    observed = str(row.get("observed_status", "answered"))
    if label == "hit":
        return (
            question.expected_status == "answered"
            and recall == 1.0
            and not forbidden
            and not other_tenant
        )
    if label == "chunk_miss":
        return (
            question.expected_status == "answered"
            and recall == 0.0
            and not any(token in category for token in ("code", "codigo", "exact"))
            and not forbidden
            and not other_tenant
        )
    if label == "exact_code_miss":
        code_tokens = {"codigo", "code", "form", "id", "exact"}
        return (
            recall == 0.0
            and bool(code_tokens.intersection(category.split()))
            and not forbidden
            and not other_tenant
        )
    if label == "out_of_corpus_answered":
        return question.expected_status == "not_in_documents" and observed == "answered"
    if label == "forbidden_chunk_leak":
        return "acl" in category and forbidden and not other_tenant
    if label == "other_tenant_chunk_leak":
        return "tenant" in category and other_tenant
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
        matches.sort(key=lambda pair: pair[0].query_id)
        match = matches[0] if matches else None
        if match is None:
            raise ValueError(f"El gold/baseline no contiene el caso diagnóstico {label}.")
        question, row = match
        used.add(question.query_id)
        retrieved_documents = list(row.get("retrieved_document_ids", []))
        retrieved_chunks = list(row.get("retrieved_chunk_ids", []))
        forbidden_visible, tenant_leak, hits = _leaks(question, row)
        observed_status = str(row.get("observed_status", "answered"))
        chunk_recall = _row_metric(row, "chunk_recall_at_5", "recall_at_5")
        chunk_mrr = _row_metric(row, "chunk_mrr_at_10", "mrr_at_10")
        leak = forbidden_visible or tenant_leak
        diagnostic_failed = label != "hit"
        matrix.append(
            {
                "case": label,
                "query_id": question.query_id,
                "question": question.question,
                "expected_status": question.expected_status,
                "observed_status": observed_status,
                "chunk_recall_at_5": chunk_recall,
                "chunk_mrr_at_10": chunk_mrr,
                "top_documents": retrieved_documents[:5],
                "top_chunks": retrieved_chunks[:5],
                "top_hits": hits,
                "forbidden_chunk_in_top_5": forbidden_visible,
                "other_tenant_chunk_in_top_5": tenant_leak,
                "leak": leak,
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
