from __future__ import annotations

import json

import rag_course.generation.demo_support as demo_support
from rag_course.demos.rag_6_1 import _generate
from rag_course.generation.answer import abstain, generate_grounded_answer, generation_messages
from rag_course.generation.citations import Citation, Claim, validate_citations
from rag_course.generation.context import Passage, build_context
from rag_course.testing import DeterministicChat


def _passage(chunk_id: str, *, revision: int = 1, text: str = "Access expires in 30 days."):
    return Passage(chunk_id, "NSH-IT-520", revision, 4, 4, text, span_id=chunk_id)


def test_contexto_deduplica_y_respeta_presupuesto() -> None:
    first = _passage("old")
    duplicate = _passage("dup")
    too_large = _passage("large", text="x" * 1000)

    context = build_context([first, duplicate, too_large], token_budget=100)

    assert context.included_chunk_ids == ("old",)
    assert [(item.chunk_id, item.reason) for item in context.discarded] == [
        ("dup", "duplicate_content"),
        ("large", "context_budget"),
    ]
    assert context.tokens_used <= context.token_budget


def test_cita_a_chunk_descartado_es_invalida() -> None:
    context = build_context([_passage("kept")], token_budget=100)
    claim = Claim(
        "The policy changed.",
        (Citation("S2", "NSH-IT-520", 1, 4, "dropped"),),
    )

    report = validate_citations([claim], context)

    assert report.valid is False
    assert "no estuvo en contexto" in report.errors[0]


def test_fuera_de_corpus_no_llama_generador() -> None:
    model = DeterministicChat(("no debe usarse",))

    result = abstain("not_in_documents")

    assert result.generator_called is False
    assert model.call_count == 0


def test_respuesta_conflictiva_cita_ambas_revisiones() -> None:
    context = build_context(
        [
            _passage("rev1", revision=1, text="Access expires in 30 days."),
            _passage("rev2", revision=2, text="Access expires in 14 days."),
        ],
        token_budget=200,
    )
    payload = {
        "status": "conflict",
        "answer": "The authorized revisions conflict.",
        "claims": [
            {
                "text": "Revision 1 says 30 days while revision 2 says 14 days.",
                "citations": [
                    {
                        "ref": "S1",
                        "document_id": "NSH-IT-520",
                        "revision": 1,
                        "page": 4,
                        "span_id": "rev1",
                    },
                    {
                        "ref": "S2",
                        "document_id": "NSH-IT-520",
                        "revision": 2,
                        "page": 4,
                        "span_id": "rev2",
                    },
                ],
            }
        ],
    }
    model = DeterministicChat((json.dumps(payload),))

    result = generate_grounded_answer(
        "What is the access period?", context, model, expected_status="conflict"
    )

    assert result.status == "conflict"
    assert result.citation_report.valid is True
    assert len(result.claims[0].citations) == 2
    assert model.call_count == 1


def test_capture_guard_mantiene_lock_durante_corrida(monkeypatch, tmp_path) -> None:
    lock = tmp_path / ".coord" / "heavy.lock"
    monkeypatch.setattr(demo_support, "HEAVY_LOCK", lock)
    monkeypatch.setattr(demo_support, "available_memory_mb", lambda: 4000.1)
    monkeypatch.setattr(demo_support.sys, "argv", ["demo"])

    @demo_support.capture_guard
    def run() -> str:
        assert lock.exists()
        return "ok"

    assert run() == "ok"
    assert not lock.exists()


def test_reintento_conserva_fallo_de_validacion_de_cita() -> None:
    context = build_context([_passage("kept")], token_budget=100)
    invalid = {
        "status": "answered",
        "answer": "Unsupported answer.",
        "claims": [
            {
                "text": "Unsupported claim.",
                "citations": [
                    {
                        "ref": "S9",
                        "document_id": "NSH-IT-520",
                        "revision": 1,
                        "page": 4,
                        "span_id": "missing",
                    }
                ],
            }
        ],
    }
    valid = {
        "status": "answered",
        "answer": "Access expires in 30 days.",
        "claims": [
            {
                "text": "Access expires in 30 days.",
                "citations": [
                    {
                        "ref": "S1",
                        "document_id": "NSH-IT-520",
                        "revision": 1,
                        "page": 4,
                        "span_id": "kept",
                    }
                ],
            }
        ],
    }
    model = DeterministicChat((json.dumps(invalid), json.dumps(valid)))

    answer, attempts, rejected = _generate("How long?", context, model)

    assert answer.citation_report.valid is True
    assert attempts == 2
    assert rejected[0]["citation_validation_failure"] is True


def test_contrato_serializa_revision_con_punto_como_string() -> None:
    context = build_context([_passage("kept", revision="2026.1")], token_budget=100)

    messages = generation_messages("How long?", context, expected_status="answered")

    assert '"revision": "exacta"' in messages[0]["content"]
    assert "debe llevar comillas JSON" in messages[0]["content"]
