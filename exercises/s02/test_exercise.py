from exercises.s02.solution import repair_table_chunk

RAW_ROW = {
    "tenant_id": "northstar-health",
    "document_id": "NSH-COMP-320",
    "revision": "2026.1",
    "title": "Records Retention Schedule",
    "headers": ["Record class", "Code", "Retention", "Owner"],
    "row": ["Security access logs", "SEC-LOG", "7 years", "Information Security"],
    "page": 3,
    "ordinal": 7,
    "allowed_roles": ["compliance"],
}


def test_repaired_table_preserves_headers_cell_and_page() -> None:
    chunk = repair_table_chunk(RAW_ROW)
    assert "Record class" in chunk["page_content"]
    assert "SEC-LOG" in chunk["page_content"]
    assert "<th>Retention</th>" in chunk["table_html"]
    assert "<td>7 years</td>" in chunk["table_html"]
    assert chunk["metadata"]["page_start"] == 3
    assert chunk["metadata"]["page_end"] == 3


def test_repaired_table_chunk_id_is_stable() -> None:
    first = repair_table_chunk(RAW_ROW)
    second = repair_table_chunk(dict(RAW_ROW))
    assert first["chunk_id"] == second["chunk_id"]
    assert first["chunk_id"].startswith("northstar-health:NSH-COMP-320:2026.1:")
