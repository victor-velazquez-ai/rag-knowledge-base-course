from exercises.s02.solution import repair_table_chunk

HTML = """
<table>
  <tr><th>Level</th><th>Deadline</th><th>Retention</th></tr>
  <tr><td>Critical</td><td>15 minutes</td><td>7 years</td></tr>
</table>
"""


def test_repara_celda_headers_html_y_pagina() -> None:
    chunk = repair_table_chunk(HTML, page=4, known_cell="15 minutes")
    assert "Level: Critical" in chunk["page_content"]
    assert "Deadline: 15 minutes" in chunk["page_content"]
    assert "Retention: 7 years" in chunk["page_content"]
    assert chunk["source_html"] == HTML
    assert chunk["metadata"]["page_start"] == 4


def test_reparacion_repite_el_mismo_chunk_id() -> None:
    first = repair_table_chunk(HTML, page=4, known_cell="15 minutes")
    second = repair_table_chunk(HTML, page=4, known_cell="15 minutes")
    assert first["chunk_id"] == second["chunk_id"]
