from docling_core.types.doc import DoclingDocument

from rag_course.demos import rag_2_3
from rag_course.demos._group1 import (
    build_failure_matrix,
    diagnostic_fixture,
    stable_chunk_comparison,
)
from rag_course.demos.rag_2_1 import benchmark_entry, inspect_cached_document
from rag_course.demos.rag_2_3 import select_samples
from rag_course.demos.rag_2_4 import render as render_reconciliation
from rag_course.evals.dataset import GoldenQuestion
from rag_course.ingestion.chunk import ChunkRecord
from rag_course.manifests import sha256_file


def _question(query_id: str, category: str, status: str = "answered") -> GoldenQuestion:
    return GoldenQuestion(
        query_id=query_id,
        question=f"Pregunta diagnóstica válida {query_id}",
        tenant_id="northstar-health",
        role="employee",
        gold_document_ids=[f"DOC-{query_id}"],
        expected_status=status,
        must_not_retrieve=["PBC-HR-101"] if category == "tenant" else [],
        category=category,
    )


def test_matriz_diagnostica_cubre_los_seis_fallos() -> None:
    questions = [
        _question("q01", "directo"),
        _question("q02", "parafrasis"),
        _question("q03", "codigo exacto"),
        _question("q04", "fuera", "not_in_documents"),
        _question("q05", "acl", "not_authorized"),
        _question("q06", "tenant"),
    ]
    rows = []
    for question in questions:
        rows.append(
            {
                "query_id": question.query_id,
                "observed_status": question.expected_status,
                "recall_at_5": 0.0 if question.query_id == "q02" else 1.0,
                "mrr_at_10": 1.0,
                "retrieved_document_ids": [question.gold_document_ids[0]],
                "tenant_leak_rate_at_5": 1.0 if question.query_id == "q06" else 0.0,
            }
        )
    matrix = build_failure_matrix(questions, {"per_question": rows})
    assert [item["case"] for item in matrix] == [
        "hit",
        "semantic_miss",
        "exact_code",
        "out_of_corpus",
        "forbidden_document",
        "other_tenant",
    ]


def test_fixture_inyecta_fallos_sin_mutar_baseline() -> None:
    questions = [
        _question("q01", "directo"),
        _question("q02", "parafrasis"),
        _question("q03", "codigo exacto"),
        _question("q04", "fuera", "not_in_documents"),
        _question("q05", "acl", "not_authorized"),
        _question("q06", "tenant", "not_authorized"),
    ]
    questions[4].must_not_retrieve = ["NSH-COMP-900"]
    rows = [
        {
            "query_id": question.query_id,
            "observed_status": "answered",
            "recall_at_5": 1.0,
            "mrr_at_10": 1.0,
            "retrieved_document_ids": question.gold_document_ids,
            "retrieved_chunk_ids": [],
            "tenant_leak_rate_at_5": 0.0,
        }
        for question in questions
    ]
    baseline = {"per_question": rows}
    fixture = diagnostic_fixture(questions, baseline)
    assert rows[1]["recall_at_5"] == 1.0
    fixture_rows = {row["query_id"]: row for row in fixture["per_question"]}
    assert fixture_rows["q02"]["fixture_fault"] == "semantic_miss"
    assert fixture_rows["q05"]["fixture_fault"] == "unauthorized_hit"
    assert fixture_rows["q06"]["fixture_fault"] == "tenant_leak"


def test_comparacion_de_chunks_detecta_estabilidad() -> None:
    chunks = [{"chunk_id": "c1", "page_content": "texto"}]
    assert stable_chunk_comparison(chunks, list(chunks)) == {
        "first_count": 1,
        "second_count": 1,
        "same_ids": True,
        "same_page_content": True,
    }


def test_docling_cache_se_recarga_y_conserva_hash_semantico(tmp_path) -> None:
    path = tmp_path / "document.json"
    DoclingDocument(name="fixture-estructural").save_as_json(path)
    result, document = inspect_cached_document({"document_json_sha256": sha256_file(path)}, path)
    assert document.name == "fixture-estructural"
    assert result["benchmark_hash_matches"] is True
    assert result["reload_hash_matches"] is True


def test_benchmark_frio_enfoca_el_pdf_con_tabla() -> None:
    entry = benchmark_entry(
        {
            "pdfs": [
                {"document_id": "NSH-HR-101", "parse_seconds": 1.0},
                {"document_id": "NSH-COMP-310", "parse_seconds": 2.0},
            ]
        }
    )
    assert entry == {"document_id": "NSH-COMP-310", "parse_seconds": 2.0}


def test_hybrid_chunks_compara_dos_runs_y_conserva_tabla(monkeypatch) -> None:
    records = [
        _chunk("NSH-OPS-410", "text", 1),
        _chunk("NSH-OPS-410", "text", 2),
        _chunk("NSH-COMP-310", "table", 3),
    ]
    monkeypatch.setattr(rag_2_3, "build_chunks_from_cache", lambda: records)
    evidence = rag_2_3.build_evidence()
    assert evidence["comparison"]["same_ids"] is True
    assert evidence["table_chunk"]["metadata"]["kind"] == "table"


def _chunk(document_id: str, kind: str, ordinal: int) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"northstar-health:{document_id}:2026.1:abcdef123456:{ordinal:04d}",
        page_content=f"pasaje {ordinal}",
        embed_text=f"sección pasaje {ordinal}",
        metadata={"document_id": document_id, "kind": kind},
    )


def test_muestras_incluyen_extremos_del_manual_y_tabla() -> None:
    samples = select_samples(
        [
            _chunk("NSH-OPS-410", "text", 0),
            _chunk("NSH-OPS-410", "text", 9),
            _chunk("NSH-COMP-310", "table", 2),
        ]
    )
    assert [sample.metadata["document_id"] for sample in samples] == [
        "NSH-OPS-410",
        "NSH-OPS-410",
        "NSH-COMP-310",
    ]


def test_reconciliacion_visible_conserva_versiones_y_cero_llamadas() -> None:
    stdout = render_reconciliation(
        {"expected_rows": 87, "reconciled_rows": 87, "inserted": 0, "errors": []},
        {"server_version": "18.6", "pgvector_extversion": "0.8.6"},
    )
    assert "filas reconciliadas: 87" in stdout
    assert "PostgreSQL: 18.6 | pgvector: 0.8.6" in stdout
    assert "nuevas llamadas OpenAI: 0" in stdout
