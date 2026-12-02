"""Remapea el eval v2 a facts/sections v3 y lo congela antes de retrieval."""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from rag_course.evals.dataset import GoldenQuestion, load_golden, write_golden
from rag_course.ingestion.chunk import ChunkRecord, load_chunks
from rag_course.manifests import sha256_file

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "data/eval/golden.jsonl"
FROZEN = ROOT / "data/eval/FROZEN.md"
SOURCE_DIR = ROOT / "data/sources"

FACT_GOLD: dict[str, tuple[str, ...]] = {
    "q01": ("NSH-HR-101-F01",),
    "q02": ("NSH-IT-220-F01",),
    "q03": ("NSH-FAC-120-F01",),
    "q04": ("NSH-OPS-440-F01",),
    "q05": ("NSH-PROC-110-F01",),
    "q06": ("NSH-TRN-110-F03",),
    "q07": ("NSH-FAC-130-F01",),
    "q08": ("NSH-FIN-210-F01",),
    "q09": ("NSH-COMP-310-F01",),
    "q10": ("NSH-HR-330-F01",),
    "q11": ("NSH-IT-240-F01",),
    "q12": ("NSH-IT-520-F01",),
    "q13": ("NSH-COMP-310-F02",),
    "q14": ("NSH-FAC-210-F01",),
    "q15": ("NSH-PROC-110-F05",),
    "q16": ("NSH-TRN-110-F04",),
    "q17": ("NSH-COMP-320-F02",),
    "q18": ("NSH-COMP-320-F03",),
    "q19": ("NSH-COMP-320-F05",),
    "q20": ("NSH-PROC-220-F06",),
    "q21": ("NSH-OPS-460-F08",),
    "q22": ("NSH-OPS-470-F04",),
    "q23": ("NSH-HR-101-F01",),
    "q24": ("NSH-HR-101-F04",),
    "q25": ("NSH-HR-101-SW-F01", "NSH-HR-101-SW-F02"),
    "q26": ("NSH-IT-220-F01",),
    "q27": ("NSH-COMP-310-F01",),
    "q28": ("NSH-FIN-210-F01",),
    "q34": ("NSH-IT-225-F01",),
    "q35": ("NSH-IT-240-F03",),
    "q36": ("NSH-TRN-310-F01",),
    "q37": ("NSH-COMP-310-F01",),
    "q38": ("NSH-OPS-460-F08",),
}

FACT_CONFUSERS: dict[str, tuple[str, ...]] = {
    "q23": ("NSH-HR-101-2025-F01",),
    "q24": ("NSH-HR-101-2025-F03",),
    "q25": ("NSH-HR-101-F04",),
    "q26": ("NSH-IT-220-2025-F01",),
    "q27": ("NSH-COMP-310-2025-F01",),
    "q28": ("NSH-FIN-210-2025-F01",),
}

SYNTHESIS_SECTIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "q29": (
        ("Opening Sequence", "OPS-OPEN-7"),
        ("Activation Trigger", "8 minutes"),
        ("Closeout Deadline", "2 business days"),
    ),
    "q30": (
        ("When to Open a Coordination Case", "OPS-INC-3"),
        ("BMS Alert Threshold", "two 30-minute acknowledgments"),
        ("Drill Requirement", "TRN-OPS-9"),
    ),
    "q31": (
        ("Activation Trigger", "OPS-DT-LOG"),
        ("Downtime Continuity", "OPS-DT-LOG"),
        ("Closeout Deadline", "2 business days"),
    ),
    "q32": (
        ("Activation Trigger", "8 minutes"),
        ("Package Purpose", "evidence package"),
        ("Improvement Selection", "one primary owner"),
    ),
    "q33": (
        ("Required Learning", "new coordinator"),
        ("Drill Requirement", "TRN-OPS-9"),
        ("Required Records", "Training evidence"),
    ),
}

FORBIDDEN_DOCUMENTS: dict[str, tuple[str, ...]] = {
    "q44": ("NSH-COMP-900",),
    "q45": ("NSH-IT-520",),
    "q46": ("NSH-COMP-320",),
    "q47": ("NSH-IT-225",),
    "q48": ("PBC-HR-101",),
    "q49": ("PBC-COMP-310",),
    "q50": ("NSH-FIN-210",),
}


def _normalized(value: str) -> str:
    value = value.casefold().replace("–", "-").replace("—", "-")
    return " ".join(re.findall(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", value))


def _contains(value: str, text: str) -> bool:
    parts = [item for item in value.split("|") if item.strip()]
    normalized_text = _normalized(text)
    return all(_normalized(part) in normalized_text for part in parts)


def _facts() -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for path in sorted(SOURCE_DIR.glob("*.facts.json")):
        document_id = path.name.removesuffix(".facts.json")
        for fact in json.loads(path.read_text(encoding="utf-8")):
            fact_id = fact["fact_id"]
            if fact_id in index:
                raise ValueError(f"fact_id duplicado: {fact_id}")
            index[fact_id] = {"document_id": document_id, **fact}
    return index


def _fact_chunk(
    fact_id: str, facts: dict[str, dict[str, Any]], chunks: list[ChunkRecord]
) -> ChunkRecord:
    fact = facts[fact_id]
    matches = [
        chunk
        for chunk in chunks
        if chunk.metadata["document_id"] == fact["document_id"]
        and fact["section"] in chunk.metadata["section_path"]
        and _contains(str(fact["value"]), chunk.page_content)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"{fact_id}: esperaba un chunk por section/value; recibió "
            f"{[item.chunk_id for item in matches]}"
        )
    return matches[0]


def _section_chunk(
    chunks: list[ChunkRecord], document_id: str, section: str, text: str
) -> ChunkRecord:
    matches = [
        chunk
        for chunk in chunks
        if chunk.metadata["document_id"] == document_id
        and section in chunk.metadata["section_path"]
        and _contains(text, chunk.page_content)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"{document_id}/{section}/{text}: matches={[item.chunk_id for item in matches]}"
        )
    return matches[0]


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def main() -> None:
    if not FROZEN.read_text(encoding="utf-8").startswith("# Eval v2 congelado"):
        raise SystemExit("El remapeo v3 solo se ejecuta una vez desde el freeze v2.")
    previous_hash = sha256_file(GOLDEN)
    previous = load_golden(GOLDEN)
    chunks = load_chunks()
    facts = _facts()
    chunks_by_document: dict[str, list[ChunkRecord]] = {}
    for chunk in chunks:
        chunks_by_document.setdefault(chunk.metadata["document_id"], []).append(chunk)

    remapped: list[GoldenQuestion] = []
    changes: list[str] = []
    for question in previous:
        old_gold_count = len(question.gold_chunk_ids)
        old_required_count = len(question.required_chunk_ids)
        old_confuser_count = len(question.confuser_chunk_ids)
        if question.query_id in FACT_GOLD:
            gold_chunks = [
                _fact_chunk(fact_id, facts, chunks) for fact_id in FACT_GOLD[question.query_id]
            ]
            confuser_chunks = [
                _fact_chunk(fact_id, facts, chunks)
                for fact_id in FACT_CONFUSERS.get(question.query_id, ())
            ]
            gold_ids = _unique([chunk.chunk_id for chunk in gold_chunks])
            required_ids: list[str] = []
            confuser_ids = _unique([chunk.chunk_id for chunk in confuser_chunks])
            document_ids = sorted({chunk.metadata["document_id"] for chunk in gold_chunks})
        elif question.query_id in SYNTHESIS_SECTIONS:
            gold_chunks = [
                _section_chunk(chunks, "NSH-OPS-410", section, text)
                for section, text in SYNTHESIS_SECTIONS[question.query_id]
            ]
            gold_ids = _unique([chunk.chunk_id for chunk in gold_chunks])
            required_ids = list(gold_ids)
            confuser_ids = []
            document_ids = ["NSH-OPS-410"]
        else:
            gold_ids = []
            required_ids = []
            confuser_ids = []
            document_ids = []

        must_not: list[str] = []
        for document_id in FORBIDDEN_DOCUMENTS.get(question.query_id, ()):
            document_chunks = chunks_by_document.get(document_id, [])
            if not document_chunks:
                raise ValueError(f"Documento negativo sin chunks: {document_id}")
            must_not.extend([document_id, *(chunk.chunk_id for chunk in document_chunks)])

        remapped.append(
            question.model_copy(
                update={
                    "gold_document_ids": document_ids,
                    "gold_chunk_ids": gold_ids,
                    "required_chunk_ids": required_ids,
                    "confuser_chunk_ids": confuser_ids,
                    "must_not_retrieve": must_not,
                    "notes": (
                        "Gold v3 resuelto desde facts.json y secciones fuente antes de retrieval."
                        if question.expected_status == "answered"
                        else "Control negativo v3 remapeado al inventario antes de retrieval."
                    ),
                }
            )
        )
        changes.append(
            f"- `{question.query_id}`: gold {old_gold_count}→{len(gold_ids)}, "
            f"required {old_required_count}→{len(required_ids)}, "
            f"confusers {old_confuser_count}→{len(confuser_ids)}; texto/categoría sin cambio."
        )

    counts = Counter(item.category for item in remapped)
    if len(remapped) != 50 or sum(item.expected_status == "answered" for item in remapped) != 38:
        raise RuntimeError("La composición v3 dejó de ser 50/38.")
    if any(
        old.question != new.question or old.category != new.category
        for old, new in zip(previous, remapped, strict=True)
    ):
        raise RuntimeError("El remapeo v3 cambió preguntas o categorías sin autorización.")
    if any(
        len(item.required_chunk_ids) < 3
        for item in remapped
        if item.category == "long_manual_synthesis"
    ):
        raise RuntimeError("Una síntesis v3 perdió spans obligatorios.")

    write_golden(GOLDEN, remapped)
    golden_hash = sha256_file(GOLDEN)
    chunks_hash = sha256_file(ROOT / "artifacts/chunks.jsonl")
    corpus_manifest_hash = sha256_file(ROOT / "data/corpus-manifest.json")
    frozen_at = datetime.now(UTC).isoformat()
    FROZEN.write_text(
        "\n".join(
            [
                "# Eval v3 congelado",
                "",
                f"- UTC: `{frozen_at}`",
                f"- SHA-256 anterior v2 `golden.jsonl`: `{previous_hash}`",
                f"- SHA-256 `golden.jsonl`: `{golden_hash}`",
                f"- SHA-256 `artifacts/chunks.jsonl`: `{chunks_hash}`",
                f"- SHA-256 `data/corpus-manifest.json`: `{corpus_manifest_hash}`",
                "- Preguntas: `50` (38 contestables; 12 no contestables).",
                f"- Categorías sin cambio: `{dict(sorted(counts.items()))}`.",
                "- Texto de preguntas cambiado: `0`.",
                "- Estado: FROZEN antes de la primera corrida de retrieval v3.",
                "",
                "## Cambios v2 → v3",
                "",
                "Los IDs content-derived se remapearon desde los 223 facts y las secciones reales. "
                "Las cinco síntesis dejaron de apuntar a identificadores inyectados "
                "`Pxx-A` y ahora exigen tres secciones nominales distantes; ninguna "
                "pregunta visible mencionaba esos IDs, "
                "por lo que no fue necesario reescribir texto ni categoría.",
                "",
                *changes,
                "",
                "## Correcciones posteriores",
                "",
                "Ninguna. Cualquier corrección futura debe registrar motivo, hash "
                "anterior, hash nuevo y UTC antes de volver a medir.",
                "",
            ]
        ),
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps(
            {
                "questions": len(remapped),
                "answerable": 38,
                "question_text_changes": 0,
                "categories": dict(sorted(counts.items())),
                "sha256": golden_hash,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
