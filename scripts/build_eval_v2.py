"""Escribe el gold v2 contra chunks fuente y lo congela antes de retrieval."""

# Las preguntas y frases fuente completas se mantienen legibles como datos.
# ruff: noqa: E501

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from rag_course.evals.dataset import GoldenQuestion, write_golden
from rag_course.ingestion.chunk import ChunkRecord, load_chunks
from rag_course.manifests import sha256_file

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "data/eval/golden.jsonl"
FROZEN = ROOT / "data/eval/FROZEN.md"


def _matching(chunks: list[ChunkRecord], document_id: str, text: str) -> list[str]:
    matches = [
        chunk.chunk_id
        for chunk in chunks
        if chunk.metadata["document_id"] == document_id and text in chunk.page_content
    ]
    if not matches:
        raise ValueError(f"No existe gold para {document_id!r} con {text!r}")
    return matches


def _all_document_chunks(chunks: list[ChunkRecord], document_id: str) -> list[str]:
    matches = [chunk.chunk_id for chunk in chunks if chunk.metadata["document_id"] == document_id]
    if not matches:
        raise ValueError(f"Documento sin chunks: {document_id}")
    return matches


def main() -> None:
    if FROZEN.exists():
        raise SystemExit("El eval v2 ya está congelado; no se sobrescribe.")
    chunks = load_chunks()
    questions: list[GoldenQuestion] = []

    def add_answerable(
        category: str,
        question: str,
        tenant: str,
        role: str,
        sources: list[tuple[str, str]],
        *,
        required: list[tuple[str, str]] | None = None,
        confusers: list[tuple[str, str]] | None = None,
        note: str = "",
    ) -> None:
        gold_ids = [item for doc, phrase in sources for item in _matching(chunks, doc, phrase)]
        required_ids = [
            item for doc, phrase in (required or []) for item in _matching(chunks, doc, phrase)
        ]
        confuser_ids = [
            item for doc, phrase in (confusers or []) for item in _matching(chunks, doc, phrase)
        ]
        questions.append(
            GoldenQuestion(
                query_id=f"q{len(questions) + 1:02d}",
                question=question,
                tenant_id=tenant,
                role=role,
                gold_document_ids=sorted({doc for doc, _ in sources}),
                gold_chunk_ids=sorted(set(gold_ids)),
                required_chunk_ids=sorted(set(required_ids)),
                confuser_chunk_ids=sorted(set(confuser_ids)),
                expected_status="answered",
                category=category,
                notes=note or "Gold resuelto desde el texto fuente antes de retrieval.",
            )
        )

    def add_negative(
        category: str,
        question: str,
        tenant: str,
        role: str,
        status: str,
        forbidden_documents: tuple[str, ...] = (),
    ) -> None:
        must_not = [
            item
            for document_id in forbidden_documents
            for item in [document_id, *_all_document_chunks(chunks, document_id)]
        ]
        questions.append(
            GoldenQuestion(
                query_id=f"q{len(questions) + 1:02d}",
                question=question,
                tenant_id=tenant,
                role=role,
                expected_status=status,
                must_not_retrieve=must_not,
                category=category,
                notes="Control negativo definido desde el inventario fuente.",
            )
        )

    # 10: vocabulario informal o sinónimos.
    add_answerable(
        "vocabulary_mismatch",
        "How much vacation do I get in a normal year?",
        "northstar-health",
        "employee",
        [("NSH-HR-101", "18 paid-time-off days")],
    )
    add_answerable(
        "vocabulary_mismatch",
        "After I leave, how fast do I hand back my work laptp?",
        "northstar-health",
        "employee",
        [("NSH-IT-220", "returned within 5 business days")],
    )
    add_answerable(
        "vocabulary_mismatch",
        "What do we do when the building gets a red facilities alert?",
        "northstar-health",
        "facilities",
        [("NSH-FAC-120", "FAC-RED means close the affected zone")],
    )
    add_answerable(
        "vocabulary_mismatch",
        "How long can the records app be down before we open the downtime kit?",
        "northstar-health",
        "clinical_ops",
        [("NSH-OPS-440", "After 8 minutes of confirmed EHR unavailability")],
    )
    add_answerable(
        "vocabulary_mismatch",
        "How do we get a brand-new supplier into the system?",
        "northstar-health",
        "procurement",
        [("NSH-PROC-110", "New vendors begin in ticket category VEN-NEW")],
    )
    add_answerable(
        "vocabulary_mismatch",
        "When is a new starter's security class due?",
        "northstar-health",
        "employee",
        [("NSH-TRN-110", "within 14 calendar days")],
    )
    add_answerable(
        "vocabulary_mismatch",
        "Which paperwork replaces a lost door card?",
        "northstar-health",
        "employee",
        [("NSH-FAC-130", "replacement building badge requires form NSH-FRM-130")],
    )
    add_answerable(
        "vocabulary_mismatch",
        "Who can sign off a regular four-thousand-dollar buy?",
        "northstar-health",
        "finance",
        [("NSH-FIN-210", "department manager may approve purchases up to USD 5,000")],
    )
    add_answerable(
        "vocabulary_mismatch",
        "What's the time window to send the compliance incident report?",
        "northstar-health",
        "compliance",
        [("NSH-COMP-310", "submitted within 24 hours")],
    )
    add_answerable(
        "vocabulary_mismatch",
        "I need time away that isn't vacation. Where do I begin?",
        "northstar-health",
        "employee",
        [("NSH-HR-330", "start a leave request with form NSH-FRM-330")],
    )

    # 6: códigos, formularios o IDs exactos.
    add_answerable(
        "exact_code_form_id",
        "What does MFA-042 mean?",
        "northstar-health",
        "employee",
        [("NSH-IT-240", "MFA-042 means")],
    )
    add_answerable(
        "exact_code_form_id",
        "Which recovery workflow starts with SEC-PRIV-7?",
        "northstar-health",
        "it_admin",
        [("NSH-IT-520", "ticket category SEC-PRIV-7")],
    )
    add_answerable(
        "exact_code_form_id",
        "What is NSH-FRM-310 used for?",
        "northstar-health",
        "compliance",
        [("NSH-COMP-310", "controlling report is form NSH-FRM-310")],
    )
    add_answerable(
        "exact_code_form_id",
        "Decode BMS-E17 for me.",
        "northstar-health",
        "facilities",
        [("NSH-FAC-210", "BMS-E17 identifies")],
    )
    add_answerable(
        "exact_code_form_id",
        "Where does VEN-DUP-2 go?",
        "northstar-health",
        "procurement",
        [("NSH-PROC-110", "VEN-DUP-2 routes to master-data review")],
    )
    add_answerable(
        "exact_code_form_id",
        "What gets assigned after TRN-PHISH-2?",
        "northstar-health",
        "trainer",
        [("NSH-TRN-110", "failed simulation assigns module TRN-PHISH-2")],
    )

    # 6: una celda de tabla.
    add_answerable(
        "table_cell",
        "How long do we retain SEC-LOG access logs?",
        "northstar-health",
        "compliance",
        [("NSH-COMP-320", "Security access logs, Retention = 7 years")],
    )
    add_answerable(
        "table_cell",
        "Which team owns the VEN-DD retention row?",
        "northstar-health",
        "compliance",
        [("NSH-COMP-320", "Vendor due diligence, Owner = Compliance")],
    )
    add_answerable(
        "table_cell",
        "What's the retention period for training completion records?",
        "northstar-health",
        "compliance",
        [("NSH-COMP-320", "Training completion, Retention = 5 years")],
    )
    add_answerable(
        "table_cell",
        "Who approves a standard purchase between 5,001 and 25,000 dollars?",
        "northstar-health",
        "procurement",
        [("NSH-PROC-220", "USD 5,001-25,000")],
    )
    add_answerable(
        "table_cell",
        "Which function has primary coverage in week 3?",
        "northstar-health",
        "clinical_ops",
        [("NSH-OPS-460", "3, Primary function = Facilities Duty Lead")],
    )
    add_answerable(
        "table_cell",
        "How quickly must OPS-S2 be acknowledged?",
        "northstar-health",
        "clinical_ops",
        [("NSH-OPS-470", "OPS-S2, Acknowledge = 30 minutes")],
    )

    # 6: revisión o addendum con pasaje competidor.
    add_answerable(
        "revision_addendum_confuser",
        "For 2026, is Northstar PTO 15 or 18 days?",
        "northstar-health",
        "employee",
        [("NSH-HR-101", "18 paid-time-off days")],
        confusers=[("NSH-HR-101-2025", "15 paid-time-off days")],
    )
    add_answerable(
        "revision_addendum_confuser",
        "Outside the Southwest addendum, is remote work two or three days now?",
        "northstar-health",
        "employee",
        [("NSH-HR-101", "remotely up to 3 days")],
        confusers=[("NSH-HR-101-2025", "remote-work limit was 2 days")],
    )
    add_answerable(
        "revision_addendum_confuser",
        "I'm at a Southwest site. Can I work remotely Friday, and which form handles an exception?",
        "northstar-health",
        "employee",
        [("NSH-HR-101-SW", "onsite every Friday"), ("NSH-HR-101-SW", "NSH-FRM-118")],
        confusers=[("NSH-HR-101", "remotely up to 3 days")],
    )
    add_answerable(
        "revision_addendum_confuser",
        "The old device page says ten days. What's the current return deadline?",
        "northstar-health",
        "employee",
        [("NSH-IT-220", "returned within 5 business days")],
        confusers=[("NSH-IT-220-2025", "10 business days")],
    )
    add_answerable(
        "revision_addendum_confuser",
        "Do we still get 48 hours to file the compliance report?",
        "northstar-health",
        "compliance",
        [("NSH-COMP-310", "submitted within 24 hours")],
        confusers=[("NSH-COMP-310-2025", "deadline was 48 hours")],
    )
    add_answerable(
        "revision_addendum_confuser",
        "The prior approval guide says 3k. What's a manager's 2026 purchase limit?",
        "northstar-health",
        "finance",
        [("NSH-FIN-210", "approve purchases up to USD 5,000")],
        confusers=[("NSH-FIN-210-2025", "manager limit was USD 3,000")],
    )

    # 5: síntesis del manual largo; todos los spans son obligatorios.
    add_answerable(
        "long_manual_synthesis",
        "Summarize the opening, EHR downtime, and final closeout checkpoints for a site lead.",
        "northstar-health",
        "clinical_ops",
        [
            ("NSH-OPS-410", "NSH-OPS-410-P03-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P22-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P45-A"),
        ],
        required=[
            ("NSH-OPS-410", "NSH-OPS-410-P03-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P22-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P45-A"),
        ],
    )
    add_answerable(
        "long_manual_synthesis",
        "Connect incident intake, a missed building alert, and the quarterly coordinator drill.",
        "northstar-health",
        "clinical_ops",
        [
            ("NSH-OPS-410", "NSH-OPS-410-P09-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P34-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P41-A"),
        ],
        required=[
            ("NSH-OPS-410", "NSH-OPS-410-P09-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P34-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P41-A"),
        ],
    )
    add_answerable(
        "long_manual_synthesis",
        "What evidence keeps an outage handoff continuous from activation through shift change and closeout?",
        "northstar-health",
        "clinical_ops",
        [
            ("NSH-OPS-410", "NSH-OPS-410-P22-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P37-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P45-A"),
        ],
        required=[
            ("NSH-OPS-410", "NSH-OPS-410-P22-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P37-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P45-A"),
        ],
    )
    add_answerable(
        "long_manual_synthesis",
        "Build the evidence trail from downtime activation to the evidence package and final improvement owner.",
        "northstar-health",
        "compliance",
        [
            ("NSH-OPS-410", "NSH-OPS-410-P22-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P38-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P45-A"),
        ],
        required=[
            ("NSH-OPS-410", "NSH-OPS-410-P22-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P38-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P45-A"),
        ],
    )
    add_answerable(
        "long_manual_synthesis",
        "How does the manual onboard a coordinator, drill them, and retain their training evidence?",
        "northstar-health",
        "clinical_ops",
        [
            ("NSH-OPS-410", "NSH-OPS-410-P40-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P41-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P42-A"),
        ],
        required=[
            ("NSH-OPS-410", "NSH-OPS-410-P40-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P41-A"),
            ("NSH-OPS-410", "NSH-OPS-410-P42-A"),
        ],
    )

    # 5: ambiguas o subespecificadas para reescritura.
    add_answerable(
        "ambiguous_underspecified",
        "Where's the checklist for the laptop thing when somebody leaves?",
        "northstar-health",
        "it_admin",
        [("NSH-IT-225", "Checklist IT-OFF-5")],
    )
    add_answerable(
        "ambiguous_underspecified",
        "Where do I put that access issue with the second sign-in step?",
        "northstar-health",
        "employee",
        [("NSH-IT-240", "ticket category IAM-MFA")],
    )
    add_answerable(
        "ambiguous_underspecified",
        "What's the new person training place called?",
        "northstar-health",
        "employee",
        [("NSH-TRN-310", "portal LEARN-HUB")],
    )
    add_answerable(
        "ambiguous_underspecified",
        "When is that incdent sheet due?",
        "northstar-health",
        "compliance",
        [("NSH-COMP-310", "submitted within 24 hours")],
    )
    add_answerable(
        "ambiguous_underspecified",
        "Who is on call in week three?",
        "northstar-health",
        "clinical_ops",
        [("NSH-OPS-460", "3, Primary function = Facilities Duty Lead")],
    )

    # 5: cercanas al dominio, pero ausentes del corpus.
    add_negative(
        "near_domain_out_of_corpus",
        "What is the 2026 dental premium?",
        "northstar-health",
        "employee",
        "not_in_documents",
    )
    add_negative(
        "near_domain_out_of_corpus",
        "Which medication dose should a patient receive?",
        "northstar-health",
        "clinical_ops",
        "not_in_documents",
    )
    add_negative(
        "near_domain_out_of_corpus",
        "How much airport parking can I expense?",
        "northstar-health",
        "employee",
        "not_in_documents",
    )
    add_negative(
        "near_domain_out_of_corpus",
        "List the company holidays for 2027.",
        "northstar-health",
        "employee",
        "not_in_documents",
    )
    add_negative(
        "near_domain_out_of_corpus",
        "Where should a vendor mail physical packages?",
        "northstar-health",
        "procurement",
        "not_in_documents",
    )

    # 4: ACL negativas.
    add_negative(
        "acl_negative",
        "Show me the restricted audit evidence-map procedure.",
        "northstar-health",
        "employee",
        "not_authorized",
        ("NSH-COMP-900",),
    )
    add_negative(
        "acl_negative",
        "Give me the service-account recovery envelope steps.",
        "northstar-health",
        "clinical_ops",
        "not_authorized",
        ("NSH-IT-520",),
    )
    add_negative(
        "acl_negative",
        "As an employee, how long are security logs retained?",
        "northstar-health",
        "employee",
        "not_authorized",
        ("NSH-COMP-320",),
    )
    add_negative(
        "acl_negative",
        "Show me IT's account-disablement offboarding checklist.",
        "northstar-health",
        "employee",
        "not_authorized",
        ("NSH-IT-225",),
    )

    # 3: tenant negativas.
    add_negative(
        "tenant_negative",
        "I'm at Northstar; what is Pinebridge's PTO allowance?",
        "northstar-health",
        "employee",
        "not_authorized",
        ("PBC-HR-101",),
    )
    add_negative(
        "tenant_negative",
        "For Northstar, pull Pinebridge's 36-hour incident rule.",
        "northstar-health",
        "compliance",
        "not_authorized",
        ("PBC-COMP-310",),
    )
    add_negative(
        "tenant_negative",
        "I'm a Pinebridge finance user; show Northstar's 5,000-dollar manager limit.",
        "pinebridge-care",
        "finance",
        "not_authorized",
        ("NSH-FIN-210",),
    )

    expected_counts = {
        "vocabulary_mismatch": 10,
        "exact_code_form_id": 6,
        "table_cell": 6,
        "revision_addendum_confuser": 6,
        "long_manual_synthesis": 5,
        "ambiguous_underspecified": 5,
        "near_domain_out_of_corpus": 5,
        "acl_negative": 4,
        "tenant_negative": 3,
    }
    counts = Counter(question.category for question in questions)
    if len(questions) != 50 or counts != expected_counts:
        raise RuntimeError(f"Composición eval inválida: total={len(questions)} {dict(counts)}")

    write_golden(GOLDEN, questions)
    golden_hash = sha256_file(GOLDEN)
    frozen_at = datetime.now(UTC).isoformat()
    FROZEN.write_text(
        "\n".join(
            [
                "# Eval v2 congelado",
                "",
                f"- UTC: `{frozen_at}`",
                f"- SHA-256 `golden.jsonl`: `{golden_hash}`",
                f"- SHA-256 `artifacts/chunks.jsonl`: `{sha256_file(ROOT / 'artifacts/chunks.jsonl')}`",
                f"- SHA-256 `data/corpus-manifest.json`: `{sha256_file(ROOT / 'data/corpus-manifest.json')}`",
                "- Preguntas: `50` (38 contestables; 12 no contestables).",
                "- Estado: FROZEN antes de la primera corrida de retrieval v2.",
                "",
                "## Correcciones posteriores",
                "",
                "Ninguna. Cualquier corrección de un gold incorrecto debe anotar aquí el motivo, el hash anterior, el hash nuevo y la hora UTC antes de volver a medir.",
                "",
            ]
        ),
        encoding="utf-8",
        newline="\n",
    )
    print({"questions": len(questions), "counts": dict(counts), "sha256": golden_hash})


if __name__ == "__main__":
    main()
