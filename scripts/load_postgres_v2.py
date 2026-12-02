"""Reemplaza filas v1, carga el índice v2 y congela evidencia PostgreSQL."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import psycopg

from rag_course.config import ARTIFACTS_ROOT, available_memory_mb
from rag_course.db import (
    DATABASE_NAME,
    monitor_postgres_rss,
    server_info,
    start_database,
)
from rag_course.ingestion.index import (
    TABLE_NAME,
    TENANT_SCHEMAS,
    load_cached_index,
)
from rag_course.manifests import write_json


def _raw_uri(connection_url: str) -> str:
    return connection_url.replace("postgresql+psycopg://", "postgresql://", 1)


def _row_counts(connection: psycopg.Connection[object]) -> dict[str, int]:
    return {
        tenant: connection.execute(f'SELECT count(*) FROM "{schema}"."{TABLE_NAME}"').fetchone()[0]
        for tenant, schema in TENANT_SCHEMAS.items()
    }


def main() -> None:
    available = available_memory_mb()
    if 0 <= available <= 3500:
        raise RuntimeError(f"RAM gate: solo {available:.1f} MiB disponibles")
    server = start_database(keep_running=True)
    connection_url = server.get_uri(DATABASE_NAME).replace(
        "postgresql://", "postgresql+psycopg://", 1
    )
    info_before = server_info(server)
    with psycopg.connect(_raw_uri(connection_url), autocommit=True) as connection:
        tables = {
            (row[0], row[1])
            for row in connection.execute(
                """
                SELECT table_schema, table_name
                FROM information_schema.tables
                WHERE table_schema = ANY(%s) AND table_name = %s
                """,
                (list(TENANT_SCHEMAS.values()), TABLE_NAME),
            ).fetchall()
        }
        expected_tables = {(schema, TABLE_NAME) for schema in TENANT_SCHEMAS.values()}
        if tables != expected_tables:
            raise RuntimeError(f"Tablas inesperadas antes de reemplazar v1: {tables}")
        previous_rows = _row_counts(connection)
        # Targets literales y allowlisted; no hay nombres derivados de entrada externa.
        connection.execute(
            'TRUNCATE TABLE "northstar_health"."knowledge_chunks", '
            '"pinebridge_care"."knowledge_chunks"'
        )

    with monitor_postgres_rss(server.get_pid()) as rss:
        reconciliation = load_cached_index(connection_url)

    with psycopg.connect(_raw_uri(connection_url)) as connection:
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
    expected_rows = {"northstar-health": 634, "pinebridge-care": 151}
    if final_rows != expected_rows or any(
        values["non_null_rows"] != final_rows[tenant] or not values["gin_index"]
        for tenant, values in fts.items()
    ):
        raise RuntimeError(f"Carga/FTS v2 inválida: rows={final_rows} fts={fts}")
    report = {
        "schema_version": 2,
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "available_memory_mb_before": available,
        "database": server_info(server),
        "previous_v1_rows_replaced": previous_rows,
        "final_rows": final_rows,
        "reconciliation": reconciliation,
        "fts": fts,
        "peak_postgres_process_tree_rss_mb": rss.peak_rss_mb,
        "server_before": info_before,
        "server_stopped": False,
    }
    write_json(ARTIFACTS_ROOT / "benchmarks/postgres-load-v2.json", report)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
