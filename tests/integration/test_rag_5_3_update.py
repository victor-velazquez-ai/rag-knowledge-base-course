from __future__ import annotations

import pytest

from rag_course.db import database_url, server_info
from rag_course.demos.rag_5_3 import run_update_transaction
from rag_course.ingestion.index import reconcile_cached_index


@pytest.mark.integration
def test_real_update_is_atomic_idempotent_and_preserves_base_manifest() -> None:
    connection_url = database_url()
    first = run_update_transaction(connection_url)
    second = run_update_transaction(connection_url)

    for result in (first, second):
        assert result["status"] == "completed"
        assert result["fault_injected"] == "injected_after_insert"
        assert result["after_failure"]["active_revision"] == "2026.2"
        assert result["after_failure"]["active_revision_count"] == 1
        assert result["after_resume"]["active_revision"] == "2026.3"
        assert result["after_resume"]["active_revision_count"] == 1
        assert set(result["after_resume"]["served_chunk_ids"]) == set(
            result["frozen_update_chunk_ids"]
        )
        assert result["orphan_ids"] == 0
        assert result["embedding_api_calls"] == 0
        assert result["base_reconciliation_after"]["reconciled_rows"] == 87

    assert reconcile_cached_index(connection_url)["reconciled_rows"] == 87
    assert server_info()["pid"] > 0
