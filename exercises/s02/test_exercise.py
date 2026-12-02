from exercises.s02.solution import repair_table_chunk

RAW_ROW = {
    "tenant_id": "northstar-health",
    "document_id": "NSH-COMP-310",
    "revision": "2026.1",
    "title": "Incident Reporting and Retention",
    "headers": ["Incident level", "Escalation deadline", "Retention"],
    "row": ["Critical", "15 minutes", "7 years"],
    "page": 4,
    "ordinal": 7,
    "allowed_roles": ["clinical_ops", "compliance"],
}


def test_repaired_table_preserves_headers_cell_and_page() -> None:
    chunk = repair_table_chunk(RAW_ROW)
    assert "Escalation deadline" in chunk["page_content"]
    assert "15 minutes" in chunk["page_content"]
    assert "<th>Retention</th>" in chunk["table_html"]
    assert "<td>7 years</td>" in chunk["table_html"]
    assert chunk["metadata"]["page_start"] == 4
    assert chunk["metadata"]["page_end"] == 4


def test_repaired_table_chunk_id_is_stable() -> None:
    first = repair_table_chunk(RAW_ROW)
    second = repair_table_chunk(dict(RAW_ROW))
    assert first["chunk_id"] == second["chunk_id"]
    assert first["chunk_id"].startswith("northstar-health:NSH-COMP-310:2026.1:")
