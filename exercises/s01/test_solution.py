import pytest

from exercises.s01.solution import validate_question_pair


def _record(query_id: str, *, status: str, must_not: list[str]) -> dict:
    return {
        "query_id": query_id,
        "question": "What is the fictional retention deadline?",
        "tenant_id": "northstar-health",
        "role": "compliance",
        "gold_document_ids": ["NSH-COMP-310"] if status == "answered" else [],
        "gold_chunk_ids": ["chunk-active"] if status == "answered" else [],
        "required_chunk_ids": [],
        "expected_status": status,
        "must_not_retrieve": must_not,
        "category": "exercise",
        "notes": "Fictional operations policy.",
    }


def test_par_gold_valido() -> None:
    result = validate_question_pair(
        _record("q98", status="answered", must_not=[]),
        _record("q99", status="not_authorized", must_not=["NSH-COMP-900"]),
        known_document_ids=["NSH-COMP-310", "NSH-COMP-900"],
        known_chunk_ids=["chunk-active"],
    )
    assert result["known_gold"] is True
    assert result["negative_is_guarded"] is True


def test_control_sin_must_not_es_rechazado() -> None:
    with pytest.raises(ValueError, match="must_not_retrieve"):
        validate_question_pair(
            _record("q98", status="answered", must_not=[]),
            _record("q99", status="not_authorized", must_not=[]),
            known_document_ids=["NSH-COMP-310"],
        )
