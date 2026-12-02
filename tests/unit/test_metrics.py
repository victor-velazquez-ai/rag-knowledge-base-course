from rag_course.evals.metrics import (
    abstention_accuracy,
    mrr_at_k,
    recall_at_k,
    span_coverage_at_k,
    tenant_leak_rate_at_k,
    unauthorized_hit_rate_at_k,
)


def test_recall_at_5_detecta_un_gold() -> None:
    assert recall_at_k({"gold"}, ["a", "gold", "b"], 5) == 1.0
    assert recall_at_k({"gold"}, ["a", "b", "gold"], 2) == 0.0


def test_mrr_at_10_premia_el_primer_rank() -> None:
    assert mrr_at_k({"gold"}, ["a", "gold", "gold"], 10) == 0.5
    assert mrr_at_k({"gold"}, ["a", "b"], 10) == 0.0


def test_span_coverage_exige_todos_los_spans() -> None:
    assert span_coverage_at_k({"a", "b", "c"}, ["x", "a", "c"], 5) == 2 / 3
    assert span_coverage_at_k({"a", "b"}, ["a", "x", "b"], 2) == 0.5


def test_unauthorized_hit_rate_at_5_es_fraccion_visible() -> None:
    assert unauthorized_hit_rate_at_k({"secret"}, ["ok", "secret", "ok2"], 5) == 1 / 3
    assert unauthorized_hit_rate_at_k({"secret"}, [], 5) == 0.0


def test_tenant_leak_rate_at_5() -> None:
    assert tenant_leak_rate_at_k("northstar-health", ["northstar-health", "pinebridge-care"]) == 0.5


def test_abstention_accuracy_ignora_preguntas_contestables() -> None:
    assert (
        abstention_accuracy(
            ["answered", "not_in_documents", "not_authorized"],
            ["retrieval_error", "not_in_documents", "answered"],
        )
        == 0.5
    )
