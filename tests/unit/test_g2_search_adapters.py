from __future__ import annotations

import pytest
from langchain_core.documents import Document

from rag_course.demos._group2_postgres import (
    dense_pgvector_rank,
    dense_sql,
    fts_postgres_rank,
    fts_query_text,
    fts_sql,
    hybrid_postgres_rank,
)
from rag_course.demos.rag_3_2 import _examples
from rag_course.retrieval.dense import dense_search
from rag_course.retrieval.lexical import lexical_search, lexical_sql


class FakeDenseStore:
    def __init__(self) -> None:
        self.call = None

    def similarity_search_with_score(self, query, k=None, filter=None, **kwargs):
        self.call = {"query": query, "k": k, "filter": filter, "kwargs": kwargs}
        document = Document(
            id="chunk-1",
            page_content="Recovery requires an authorized IT administrator.",
            metadata={
                "document_id": "NSH-IT-520",
                "tenant_id": "northstar-health",
                "page_start": 2,
                "page_end": 2,
                "allowed_roles": ["it_admin"],
            },
        )
        return [(document, 0.12)]


def test_dense_pasa_filtro_antes_de_recuperar() -> None:
    store = FakeDenseStore()
    filter_ = {"tenant_id": "northstar-health", "acl_key": "it_admin"}
    hits = dense_search(store, "recover service account", k=5, authorization_filter=filter_)
    assert store.call == {
        "query": "recover service account",
        "k": 5,
        "filter": filter_,
        "kwargs": {},
    }
    assert hits[0].chunk_id == "chunk-1" and hits[0].dense_score == 0.12


def test_dense_rechaza_busqueda_sin_filtro() -> None:
    with pytest.raises(ValueError, match="autorización"):
        dense_search(FakeDenseStore(), "query", authorization_filter={})


class FakeCursor:
    def fetchall(self):
        return [
            (
                "chunk-code",
                "Use procedure NSH-IT-520 for service account recovery.",
                {
                    "document_id": "NSH-IT-520",
                    "tenant_id": "northstar-health",
                    "page_start": 1,
                    "page_end": 1,
                    "allowed_roles": ["it_admin"],
                },
                0.73,
            )
        ]


class FakeConnection:
    def __init__(self) -> None:
        self.query = ""
        self.params = ()

    def execute(self, query, params):
        self.query = query
        self.params = params
        return FakeCursor()


def test_fts_aplica_tenant_y_acl_dentro_del_sql() -> None:
    connection = FakeConnection()
    hits = lexical_search(
        connection,
        "NSH-IT-520",
        tenant_id="northstar-health",
        role="it_admin",
        schema="northstar_health",
        table="rag_chunks",
        k=10,
    )
    assert "websearch_to_tsquery" in connection.query
    assert "allowed_roles" in connection.query and "tenant_id" in connection.query
    assert connection.params == (
        "NSH-IT-520",
        "northstar-health",
        "it_admin",
        "NSH-IT-520",
        10,
    )
    assert hits[0].lexical_score == 0.73


def test_fts_rechaza_identificador_sql_no_allowlisteado() -> None:
    with pytest.raises(ValueError, match="inválidos"):
        lexical_sql("northstar_health; DROP SCHEMA public", "rag_chunks")


EVAL_ROW = {
    "query_id": "q01",
    "question": "How do I recover service account NSH-IT-520?",
    "tenant_id": "northstar-health",
    "role": "it_admin",
}
DB_METADATA = {
    "document_id": "NSH-IT-520",
    "tenant_id": "northstar-health",
    "page_start": 1,
    "page_end": 1,
    "allowed_roles": ["it_admin"],
}


class DbCursor:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class DbConnection:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def execute(self, query, params):
        self.calls.append((query, params))
        return DbCursor(self.rows[len(self.calls) - 1])


def test_pgvector_exacto_prefiltra_tenant_y_acl_en_sql() -> None:
    connection = DbConnection([[("chunk-code", "Recovery procedure.", DB_METADATA, 0.91)]])
    hits = dense_pgvector_rank(connection, EVAL_ROW, [0.1, -0.2], limit=5)
    query, params = connection.calls[0]
    assert "embedding <=> request.query_embedding" in query
    assert "tenant_id" in query and "allowed_roles" in query
    assert 'FROM "northstar_health"."knowledge_chunks"' in query
    assert params == ("[0.1,-0.2]", "northstar-health", "it_admin", 5)
    assert hits[0].dense_score == 0.91 and hits[0].dense_rank == 1


def test_postgres_fts_usa_columna_generada_y_funciones_reales() -> None:
    connection = DbConnection([[("chunk-code", "Recovery procedure.", DB_METADATA, 0.73)]])
    hits = fts_postgres_rank(connection, EVAL_ROW, limit=10)
    query, params = connection.calls[0]
    assert "websearch_to_tsquery" in query and "ts_rank_cd(fts" in query
    assert "fts @@ request.tsquery" in query
    assert "tenant_id" in query and "allowed_roles" in query
    assert params == ("NSH-IT-520", "northstar-health", "it_admin", 10)
    assert hits[0].lexical_score == 0.73 and hits[0].lexical_rank == 1


def test_postgres_permite_rewrite_y_documento_sin_relajar_acl() -> None:
    rows = [[("chunk-code", "Recovery procedure.", DB_METADATA, 0.91)]]
    dense_connection = DbConnection(rows)
    dense_pgvector_rank(
        dense_connection,
        EVAL_ROW,
        [0.1, -0.2],
        document_id="NSH-IT-520",
    )
    dense_query, dense_params = dense_connection.calls[0]
    assert "document_id" in dense_query
    assert "tenant_id" in dense_query and "allowed_roles" in dense_query
    assert dense_params == (
        "[0.1,-0.2]",
        "northstar-health",
        "it_admin",
        "NSH-IT-520",
        10,
    )

    fts_connection = DbConnection(rows)
    fts_postgres_rank(
        fts_connection,
        EVAL_ROW,
        query="the laptop return form",
        document_id="NSH-IT-520",
    )
    fts_query, fts_params = fts_connection.calls[0]
    assert "document_id" in fts_query
    assert "tenant_id" in fts_query and "allowed_roles" in fts_query
    assert fts_params == (
        "the OR laptop OR return OR form",
        "northstar-health",
        "it_admin",
        "NSH-IT-520",
        10,
    )


def test_hibrido_fusiona_rangos_de_ambas_consultas_db() -> None:
    other = {**DB_METADATA, "document_id": "NSH-OPS-410"}
    connection = DbConnection(
        [
            [
                ("dense-first", "Semantic result.", other, 0.92),
                ("shared", "Shared result.", DB_METADATA, 0.85),
            ],
            [
                ("shared", "Shared result.", DB_METADATA, 0.81),
                ("fts-second", "Exact code.", DB_METADATA, 0.75),
            ],
        ]
    )
    rankings = hybrid_postgres_rank(connection, EVAL_ROW, [0.1, -0.2])
    assert [hit.chunk_id for hit in rankings["rrf"]][:3] == [
        "shared",
        "dense-first",
        "fts-second",
    ]
    assert rankings["rrf"][0].dense_rank == 2
    assert rankings["rrf"][0].lexical_rank == 1


def test_preparacion_fts_acota_codigos_frases_y_prosa() -> None:
    assert fts_query_text("Use NSH-IT-520-R4 now") == "NSH-IT-520-R4"
    assert fts_query_text("When is NORTHSTAR AMBER used?") == '"NORTHSTAR AMBER"'
    assert fts_query_text("paid time off allowance") == "paid OR time OR off OR allowance"


def test_ejemplos_hibridos_se_eligen_por_orden_congelado_no_por_resultado() -> None:
    rows = [
        {
            "query_id": "semantic-first",
            "question": "How fast do I return the laptop?",
            "category": "vocabulary_mismatch",
            "expected_status": "answered",
        },
        {
            "query_id": "code-first",
            "question": "Where is NSH-FRM-310?",
            "category": "exact_code_form",
            "expected_status": "answered",
        },
        {
            "query_id": "code-second",
            "question": "Where is NSH-FRM-999?",
            "category": "exact_code_form",
            "expected_status": "answered",
        },
    ]
    assert [row["query_id"] for row in _examples(rows)] == ["semantic-first", "code-first"]


@pytest.mark.parametrize("builder", [dense_sql, fts_sql])
def test_sql_db_rechaza_identificadores_fuera_de_allowlist(builder) -> None:
    with pytest.raises(ValueError, match="allowlist"):
        builder("northstar_health; DROP SCHEMA public")
