import pytest

from rag_course.budget import OpenAILedger, estimate_chat_worst_case, request_hash


def test_hash_de_request_es_estable() -> None:
    first = request_hash("chat", "model", {"a": 1, "b": 2})
    second = request_hash("chat", "model", {"b": 2, "a": 1})
    assert first == second


def test_ledger_reserva_finaliza_y_respeta_cap(tmp_path) -> None:
    ledger = OpenAILedger(tmp_path / "ledger.json", hard_cap_usd=0.001)
    reservation = ledger.reserve(
        request_hash="abc",
        lesson_id="rag-test",
        kind="chat",
        estimated_max_usd=0.0005,
        lesson_cap_usd=0.0005,
    )
    ledger.finish(reservation, input_tokens=1, output_tokens=1, cost_usd=0.000001)
    assert ledger.snapshot()["total_cost_usd"] == 0.000001
    with pytest.raises(RuntimeError, match="cap"):
        ledger.reserve(
            request_hash="def",
            lesson_id="rag-test",
            kind="chat",
            estimated_max_usd=0.0005,
            lesson_cap_usd=0.0004,
        )


def test_estimacion_incluye_salida_maxima() -> None:
    tokens, cost = estimate_chat_worst_case([{"role": "user", "content": "hola"}], 200)
    assert tokens >= 128
    assert cost > 0
