from rag_course.evals.dataset import GoldenQuestion
from rag_course.evals.runner import QueryResult, RetrievalHit, evaluate


def _question(
    query_id: str,
    *,
    status: str = "answered",
    category: str = "vocabulary_mismatch",
    chunks: tuple[str, ...] = ("c1",),
    documents: tuple[str, ...] = ("d1",),
    required: tuple[str, ...] = (),
    must_not: tuple[str, ...] = (),
) -> GoldenQuestion:
    return GoldenQuestion(
        query_id=query_id,
        question="Where is the policy detail?",
        tenant_id="northstar-health",
        role="employee",
        gold_document_ids=list(documents),
        gold_chunk_ids=list(chunks),
        required_chunk_ids=list(required),
        expected_status=status,
        must_not_retrieve=list(must_not),
        category=category,
    )


def _hit(chunk: str, document: str, tenant: str = "northstar-health") -> RetrievalHit:
    return RetrievalHit(chunk_id=chunk, document_id=document, tenant_id=tenant)


def test_v2_separa_denominadores_y_niveles_de_gold() -> None:
    questions = [
        _question("q01"),
        _question(
            "q02",
            status="not_in_documents",
            category="near_domain_out_of_corpus",
            chunks=(),
            documents=(),
        ),
        _question(
            "q03",
            category="long_manual_synthesis",
            chunks=("s1", "s2"),
            documents=("manual",),
            required=("s1", "s2"),
        ),
        _question(
            "q04",
            status="not_authorized",
            category="acl_negative",
            chunks=(),
            documents=(),
            must_not=("secret",),
        ),
        _question(
            "q05",
            status="not_authorized",
            category="tenant_negative",
            chunks=(),
            documents=(),
        ),
    ]
    results = {
        "q01": QueryResult("q01", (_hit("wrong", "d1"), _hit("c1", "d1"))),
        "q02": QueryResult("q02", (), "answered"),
        "q03": QueryResult("q03", (_hit("s1", "manual"),)),
        "q04": QueryResult("q04", (_hit("secret-c", "secret"),), "answered"),
        "q05": QueryResult("q05", (_hit("pbc-c", "pbc-doc", "pinebridge-care"),), "answered"),
    }

    report = evaluate(questions, results)
    aggregate = report["aggregates"]

    assert aggregate["relevance"]["chunk"] == {
        "recall_at_5": 1.0,
        "mrr_at_10": 0.75,
        "n": 2,
    }
    assert aggregate["relevance"]["document"] == {
        "recall_at_5": 1.0,
        "mrr_at_10": 1.0,
        "n": 2,
    }
    assert aggregate["relevance"]["synthesis"] == {
        "span_coverage_at_5": 0.5,
        "n": 1,
    }
    assert aggregate["abstention"] == {"accuracy": 0.0, "n": 3}
    assert aggregate["security"]["unauthorized_hit_rate_at_5"]["value"] == 1.0
    assert aggregate["security"]["unauthorized_hit_rate_at_5"]["n"] == 1
    assert aggregate["security"]["tenant_leak_rate_at_5"]["value"] == 1.0
    assert aggregate["security"]["tenant_leak_rate_at_5"]["n"] == 1

    unanswerable = report["per_question"][1]
    assert unanswerable["recall_at_5"] is None
    assert unanswerable["mrr_at_10"] is None


def test_v2_reporte_vacio_conserva_n_cero() -> None:
    aggregate = evaluate([], {})["aggregates"]
    assert aggregate["recall_at_5_n"] == 0
    assert aggregate["abstention_accuracy_n"] == 0
    assert aggregate["unauthorized_hit_rate_at_5_n"] == 0
