from __future__ import annotations

import pytest

from rag_course.demos._group3_postgres import (
    authorized_dense_sql,
    authorized_fts_sql,
    dense_authorized,
    fts_authorized,
    fts_query_text,
    rrf_database_hits,
)
from rag_course.demos.rag_5_3 import _active_revision, _evidence_pair

METADATA = {
    "chunk_id": "northstar-health:NSH-COMP-900:2026.1:hash:0001",
    "document_id": "NSH-COMP-900",
    "tenant_id": "northstar-health",
    "revision": "2026.1",
    "page_start": 2,
    "page_end": 2,
    "allowed_roles": ["compliance"],
}
ROW = {
    "query_id": "q51",
    "question": "show the restricted audit closeout steps",
    "tenant_id": "northstar-health",
    "role": "compliance",
}


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class Connection:
    def __init__(self):
        self.calls = []

    def execute(self, query, params):
        self.calls.append((query, params))
        return Cursor([(METADATA["chunk_id"], "Restricted steps.", METADATA, 0.91)])


@pytest.mark.parametrize("builder", [authorized_dense_sql, authorized_fts_sql])
def test_sql_filtra_acl_y_tenant_antes_de_ranking_y_limit(builder) -> None:
    sql = builder("northstar_health")
    where = sql.index("WHERE")
    order = sql.index("ORDER BY")
    limit = sql.index("LIMIT")
    assert where < order < limit
    assert "tenant_id" in sql[where:order]
    assert "allowed_roles" in sql[where:order]


@pytest.mark.parametrize("builder", [authorized_dense_sql, authorized_fts_sql])
def test_sql_rechaza_schema_no_allowlisteado(builder) -> None:
    with pytest.raises(ValueError, match="allowlist"):
        builder("northstar_health; DROP SCHEMA public")


def test_dense_devuelve_metadata_citable_y_traza_postgres() -> None:
    connection = Connection()
    hits = dense_authorized(connection, ROW, [0.1, -0.2], limit=5)
    query, params = connection.calls[0]
    assert "embedding <=>" in query
    assert params == ("[0.1,-0.2]", "northstar-health", "compliance", 5)
    assert hits[0].channel == "pgvector-exact"
    assert hits[0].revision == "2026.1"
    assert hits[0].as_chunk()["metadata"]["allowed_roles"] == ["compliance"]


def test_fts_permite_rewrite_nuevo_sin_embedding() -> None:
    connection = Connection()
    hits = fts_authorized(connection, ROW, query="audit response closeout", limit=3)
    query, params = connection.calls[0]
    assert "websearch_to_tsquery" in query and "fts @@" in query
    assert params == (
        "audit OR response OR closeout",
        "northstar-health",
        "compliance",
        3,
    )
    assert hits[0].channel == "postgres-fts"


def test_fts_estricto_conserva_la_consulta_para_politica_de_abstencion() -> None:
    connection = Connection()
    fts_authorized(
        connection,
        ROW,
        query="outside corpus phrase",
        prepare_query=False,
        limit=5,
    )
    assert connection.calls[0][1][0] == "outside corpus phrase"


def test_fts_conserva_codigo_exacto_y_acota_prosa() -> None:
    assert fts_query_text("the form NSH-FRM-IT-204 please") == "NSH-FRM-IT-204"
    assert fts_query_text("laptop thing form") == "laptop OR thing OR form"


def test_rrf_fusiona_posiciones_sin_mezclar_scores() -> None:
    connection = Connection()
    dense = dense_authorized(connection, ROW, [0.1, -0.2], limit=5)
    lexical = fts_authorized(connection, ROW, limit=5)
    fused = rrf_database_hits([dense, lexical])
    assert fused[0].chunk_id == METADATA["chunk_id"]
    assert fused[0].score == pytest.approx(2 / 61)
    assert fused[0].channel == "rrf(pgvector-exact,postgres-fts)"


def revision_chunk(chunk_id: str, revision: str, state: str, section: str) -> dict:
    return {
        "page_content": f"content {revision}",
        "metadata": {
            "chunk_id": chunk_id,
            "document_id": "NSH-IT-220",
            "tenant_id": "northstar-health",
            "revision": revision,
            "revision_state": state,
            "section_path": [section],
            "page_start": 1,
            "page_end": 1,
        },
    }


def test_update_elige_revision_marcada_active_sin_inferir_por_nombre() -> None:
    chunks = [
        revision_chunk("newer-name", "2026.9", "superseded", "Device return"),
        revision_chunk("active", "2026.2", "active", "Device return"),
    ]
    revision, active = _active_revision(chunks)
    assert revision == "2026.2"
    assert [item["metadata"]["chunk_id"] for item in active] == ["active"]


def test_update_exige_seccion_comparable_para_evidencia_de_conflicto() -> None:
    old = revision_chunk("old", "2026.2", "active", "Device return")
    new = revision_chunk("new", "2026.3", "staged", "Device return")
    pair = _evidence_pair([old], (new,))
    assert pair == (old, new)


def test_update_compara_contenido_si_cambio_el_nombre_de_seccion() -> None:
    old = revision_chunk("old", "2026.2", "active", "Timing")
    old["page_content"] = "Assigned device return is due in five business days."
    new = revision_chunk("new", "2026.3", "staged", "Device return window")
    new["page_content"] = "Assigned device return is due in three business days."
    assert _evidence_pair([old], (new,)) == (old, new)
