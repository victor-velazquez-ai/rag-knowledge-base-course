from __future__ import annotations

import pytest

from rag_course.db import database_url, server_info
from rag_course.demos.rag_5_3 import load_update_inputs, run_update_transaction
from rag_course.ingestion.index import reconcile_cached_index


@pytest.mark.integration
def test_real_update_is_atomic_idempotent_and_preserves_base_manifest() -> None:
    connection_url = database_url()
    inputs = load_update_inputs()
    first = run_update_transaction(connection_url)
    second = run_update_transaction(connection_url)

    for result in (first, second):
        assert result["status"] == "completed"
        assert result["fault_injected"] == "fault_after_insert"
        assert result["after_failure"]["active_revision"] == inputs.old_revision
        assert result["after_failure"]["active_revision_count"] == 1
        assert result["after_failure"]["served_revisions"] == [inputs.old_revision]
        assert result["after_resume"]["active_revision"] == inputs.new_revision
        assert result["after_resume"]["active_revision_count"] == 1
        assert set(result["after_resume"]["served_chunk_ids"]) == set(
            result["frozen_update_chunk_ids"]
        )
        assert result["orphan_ids"] == 0
        assert result["embedding_api_calls"] == 0
        assert (
            result["base_reconciliation_after"]["reconciled_rows"]
            == result["base_reconciliation_after"]["expected_rows"]
        )

    reconciliation = reconcile_cached_index(connection_url)
    assert reconciliation["reconciled_rows"] == reconciliation["expected_rows"]
    assert server_info()["pid"] > 0
