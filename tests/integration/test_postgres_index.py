from __future__ import annotations

import pytest

from rag_course.db import database, server_info
from rag_course.ingestion.index import load_cached_index

pytestmark = pytest.mark.integration


def test_cached_index_reconciles_without_api_calls() -> None:
    with database() as connection_url:
        result = load_cached_index(connection_url)
        database_info = server_info()
    assert result == {
        "inserted": 0,
        "expected_rows": 785,
        "reconciled_rows": 785,
        "errors": [],
    }
    assert database_info["server_version"].startswith("18.")
    assert database_info["pgvector_extversion"] in {"0.8.6", "0.8.7"}
