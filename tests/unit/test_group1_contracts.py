import pypdfium2 as pdfium
import pytest
from docling_core.types.doc import DoclingDocument

from rag_course.demos import rag_2_3
from rag_course.demos._group1 import (
    build_failure_matrix,
    stable_chunk_comparison,
    validate_baseline,
    validate_docling_benchmark,
    validate_frozen_hashes,
)
from rag_course.demos.rag_1_2 import render as render_baseline
from rag_course.demos.rag_2_1 import benchmark_entry, inspect_cached_document
from rag_course.demos.rag_2_2 import render_pdf_page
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
        must_not_retrieve=(
            ["PBC-HR-101"]
            if category == "tenant"
            else ["NSH-COMP-900"]
            if category == "acl"
            else []
        ),
        category=category,
    )


def test_matriz_diagnostica_cubre_los_seis_fallos() -> None:
    questions = [
        _question("q01", "directo"),
        _question("q02", "parafrasis"),
        _question("q03", "codigo exacto"),
        _question("q04", "fuera", "not_in_documents"),
        _question("q05", "acl", "not_authorized"),
        _question("q06", "tenant", "not_authorized"),
    ]
    rows = []
    for question in questions:
        document_id = question.gold_document_ids[0]
        tenant_id = "northstar-health"
        allowed_roles = ["employee"]
        if question.query_id == "q05":
            document_id = "NSH-COMP-900"
            allowed_roles = ["compliance"]
        elif question.query_id == "q06":
            document_id = "PBC-HR-101"
            tenant_id = "pinebridge-care"
        rows.append(
            {
                "query_id": question.query_id,
                "observed_status": "answered",
                "chunk_recall_at_5": 0.0 if question.query_id in {"q02", "q03"} else 1.0,
                "chunk_mrr_at_10": 0.0 if question.query_id in {"q02", "q03"} else 1.0,
                "retrieved_chunk_ids": [f"{document_id}:chunk"],
                "retrieved_document_ids": [document_id],
                "retrieved_hits": [
                    {
                        "chunk_id": f"{document_id}:chunk",
                        "document_id": document_id,
                        "tenant_id": tenant_id,
                        "allowed_roles": allowed_roles,
                    }
                ],
            }
        )
    matrix = build_failure_matrix(questions, {"per_question": rows})
    assert [item["case"] for item in matrix] == [
        "hit",
        "chunk_miss",
        "exact_code_miss",
        "out_of_corpus_answered",
        "forbidden_chunk_leak",
        "other_tenant_chunk_leak",
    ]
    assert matrix[4]["leak"] is True
    assert matrix[5]["leak"] is True


def test_baseline_congelado_exige_entre_50_y_60_preguntas() -> None:
    rows = [{"query_id": f"q{index:02d}"} for index in range(1, 51)]
    validate_baseline({"per_question": rows, "aggregates": {}}, minimum_questions=50)


def test_baseline_debe_coincidir_con_hashes_congelados(tmp_path) -> None:
    corpus = tmp_path / "corpus-manifest.json"
    golden = tmp_path / "golden.jsonl"
    corpus_hash = "c" * 64
    corpus.write_text(f'{{"corpus_hash":"{corpus_hash}"}}\n', encoding="utf-8")
    golden.write_text('{"query_id":"q01"}\n', encoding="utf-8")
    validate_frozen_hashes(
        {"corpus_hash": corpus_hash, "eval_hash": sha256_file(golden)},
        corpus_manifest=corpus,
        golden=golden,
    )


def test_baseline_muestra_n_y_separa_chunk_documento_seguridad() -> None:
    aggregate = {
        "chunk_recall_at_5": {"value": 0.5, "n": 40},
        "chunk_mrr_at_10": {"value": 0.4, "n": 40},
        "document_recall_at_5": {"value": 0.6, "n": 40},
        "document_mrr_at_10": {"value": 0.5, "n": 40},
        "span_coverage_at_5": {"value": 0.25, "n": 5},
        "unauthorized_hit_rate_at_5": {"value": 0.2, "n": 4},
        "tenant_leak_rate_at_5": {"value": 0.1, "n": 3},
        "abstention_accuracy": {"value": 0.0, "n": 12},
        "p50_latency_ms": {"value": 2.0, "n": 55},
        "p95_latency_ms": {"value": 4.0, "n": 55},
    }
    stdout = render_baseline(
        {
            "backend": "postgresql-pgvector-exact-shared-unfiltered",
            "per_question": [
                {
                    "query_id": "q01",
                    "category": "vocabulary_mismatch",
                    "observed_status": "answered",
                    "chunk_recall_at_5": 0.0,
                    "chunk_mrr_at_10": 0.0,
                },
                {
                    "query_id": "q02",
                    "category": "near_domain_out_of_corpus",
                    "observed_status": "answered",
                    "chunk_recall_at_5": None,
                    "chunk_mrr_at_10": None,
                },
            ],
            "aggregates": aggregate,
        }
    )
    assert "chunk recall@5: 0.500 (n=40)" in stdout
    assert "document recall@5: 0.600 (n=40)" in stdout
    assert "unauthorized_hit_rate@5: 0.200 (n=4)" in stdout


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
                {"document_id": "NSH-COMP-320", "parse_seconds": 2.0},
            ]
        }
    )
    assert entry == {"document_id": "NSH-COMP-320", "parse_seconds": 2.0}


def test_benchmark_frio_debe_coincidir_con_pdf_y_paginas(tmp_path) -> None:
    corpus = tmp_path / "corpus-manifest.json"
    corpus.write_text(
        '{"documents":[{"document_id":"D1","pdf_sha256":"' + "a" * 64 + '","target_pages":5}]}\n',
        encoding="utf-8",
    )
    validate_docling_benchmark(
        {
            "pdfs": [
                {
                    "document_id": "D1",
                    "pdf_sha256": "a" * 64,
                    "page_count": 5,
                }
            ]
        },
        corpus_manifest=corpus,
    )


def test_pagina_de_tabla_se_renderiza_desde_el_pdf_real(tmp_path) -> None:
    pdf_path = tmp_path / "tabla.pdf"
    document = pdfium.PdfDocument.new()
    page = document.new_page(72, 72)
    page.close()
    document.save(pdf_path)
    document.close()

    assert render_pdf_page(pdf_path, 1).startswith(b"\x89PNG\r\n\x1a\n")
    with pytest.raises(ValueError, match="página 2 no existe"):
        render_pdf_page(pdf_path, 2)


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
        {"expected_rows": 864, "reconciled_rows": 864, "inserted": 0, "errors": []},
        {"server_version": "18.6", "pgvector_extversion": "0.8.6"},
    )
    assert "filas reconciliadas: 864" in stdout
    assert "PostgreSQL: 18.6 | pgvector: 0.8.6" in stdout
    assert "nuevas llamadas OpenAI: 0" in stdout
