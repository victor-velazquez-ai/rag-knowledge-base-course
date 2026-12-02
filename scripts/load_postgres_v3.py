"""Reemplaza filas v2 en el PostgreSQL activo y reconcilia el índice v3."""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from typing import Any

import psycopg

from rag_course.config import ARTIFACTS_ROOT
from rag_course.db import PGDATA, database_url, monitor_postgres_rss
from rag_course.heavy import heavy_lock
from rag_course.ingestion.chunk import load_chunks
from rag_course.ingestion.index import TABLE_NAME, TENANT_SCHEMAS, load_cached_index
from rag_course.manifests import write_json

AUXILIARY_V2_TABLES = (
    ("northstar_health", "raptor_nodes"),
    ("northstar_health", "update_demo_chunks"),
    ("northstar_health", "update_demo_revisions"),
)


def _raw_uri(connection_url: str) -> str:
    return connection_url.replace("postgresql+psycopg://", "postgresql://", 1)


def _row_counts(connection: psycopg.Connection[Any]) -> dict[str, int]:
    return {
        tenant: connection.execute(f'SELECT count(*) FROM "{schema}"."{TABLE_NAME}"').fetchone()[0]
        for tenant, schema in TENANT_SCHEMAS.items()
    }


def _table_exists(connection: psycopg.Connection[Any], schema: str, table: str) -> bool:
    return bool(
        connection.execute(
            """
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = %s AND table_name = %s
            """,
            (schema, table),
        ).fetchone()
    )


def _database_info(connection: psycopg.Connection[Any], pid: int) -> dict[str, Any]:
    return {
        "server_version": connection.execute("SHOW server_version").fetchone()[0],
        "pgvector_extversion": connection.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()[0],
        "pid": pid,
        "pgdata": str(PGDATA),
        "lifecycle": "reused-running-server",
    }


def main() -> None:
    with heavy_lock("postgres-replace-reconcile-v3") as gate:
        connection_url = database_url()
        raw_uri = _raw_uri(connection_url)
        pid = int((PGDATA / "postmaster.pid").read_text(encoding="utf-8").splitlines()[0])
        with psycopg.connect(raw_uri, autocommit=True) as connection:
            database = _database_info(connection, pid)
            previous_rows = _row_counts(connection)
            cleared_auxiliary_rows: dict[str, int] = {}
            existing_auxiliary: list[tuple[str, str]] = []
            for schema, table in AUXILIARY_V2_TABLES:
                if not _table_exists(connection, schema, table):
                    continue
                existing_auxiliary.append((schema, table))
                key = f"{schema}.{table}"
                cleared_auxiliary_rows[key] = connection.execute(
                    f'SELECT count(*) FROM "{schema}"."{table}"'
                ).fetchone()[0]
            if existing_auxiliary:
                targets = ", ".join(f'"{schema}"."{table}"' for schema, table in existing_auxiliary)
                connection.execute(f"TRUNCATE TABLE {targets}")
            connection.execute(
                'TRUNCATE TABLE "northstar_health"."knowledge_chunks", '
                '"pinebridge_care"."knowledge_chunks"'
            )

        with monitor_postgres_rss(pid) as rss:
            reconciliation = load_cached_index(connection_url)

        chunks = load_chunks()
        expected_rows = dict(Counter(chunk.metadata["tenant_id"] for chunk in chunks))
        with psycopg.connect(raw_uri) as connection:
            final_rows = _row_counts(connection)
            fts = {
                tenant: {
                    "non_null_rows": connection.execute(
                        f'SELECT count(*) FROM "{schema}"."{TABLE_NAME}" WHERE fts IS NOT NULL'
                    ).fetchone()[0],
                    "gin_index": bool(
                        connection.execute(
                            """
                            SELECT 1 FROM pg_indexes
                            WHERE schemaname = %s AND tablename = %s
                              AND indexdef ILIKE '%%USING gin (fts)%%'
                            """,
                            (schema, TABLE_NAME),
                        ).fetchone()
                    ),
                }
                for tenant, schema in TENANT_SCHEMAS.items()
            }
            auxiliary_final_rows = {
                f"{schema}.{table}": connection.execute(
                    f'SELECT count(*) FROM "{schema}"."{table}"'
                ).fetchone()[0]
                for schema, table in AUXILIARY_V2_TABLES
                if _table_exists(connection, schema, table)
            }

        if final_rows != expected_rows or any(
            values["non_null_rows"] != final_rows[tenant] or not values["gin_index"]
            for tenant, values in fts.items()
        ):
            raise RuntimeError(
                f"Carga/FTS v3 inválida: expected={expected_rows} rows={final_rows} fts={fts}"
            )
        if any(auxiliary_final_rows.values()):
            raise RuntimeError(f"Quedaron filas auxiliares v2: {auxiliary_final_rows}")

        report = {
            "schema_version": 3,
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "memory_gate": gate,
            "database": database,
            "previous_v2_rows_replaced": previous_rows,
            "cleared_auxiliary_v2_rows": cleared_auxiliary_rows,
            "final_rows": final_rows,
            "reconciliation": reconciliation,
            "fts": fts,
            "auxiliary_final_rows": auxiliary_final_rows,
            "peak_postgres_process_tree_rss_mb": rss.peak_rss_mb,
            "server_started": False,
            "server_stopped": False,
        }
        write_json(ARTIFACTS_ROOT / "benchmarks/postgres-load-v3.json", report)
        print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
