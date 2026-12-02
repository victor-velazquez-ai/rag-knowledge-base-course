from rag_course.ingestion.table_chunks import build_table_row_chunks, parse_table_html

HTML = """
<table>
  <tr><th>Level</th><th>Deadline</th><th>Retention</th></tr>
  <tr><td>Critical</td><td>15 minutes</td><td>7 years</td></tr>
</table>
"""


def _chunks():
    return build_table_row_chunks(
        HTML,
        tenant_id="northstar-health",
        document_id="NSH-COMP-310",
        revision="2026.1",
        title="Incident Reporting and Retention",
        section_path=["Retention matrix"],
        page=4,
        allowed_roles=["compliance"],
        knowledge_version="2026-12-01",
    )


def test_tabla_conserva_headers_celda_y_pagina() -> None:
    rows = parse_table_html(HTML)
    assert rows[0][0].is_header is True
    chunk = _chunks()[0]
    assert "Level: Critical" in chunk["page_content"]
    assert "Deadline: 15 minutes" in chunk["page_content"]
    assert chunk["metadata"]["page_start"] == 4
    assert chunk["metadata"]["page_end"] == 4


def test_chunk_id_de_tabla_es_estable() -> None:
    assert _chunks()[0]["chunk_id"] == _chunks()[0]["chunk_id"]
