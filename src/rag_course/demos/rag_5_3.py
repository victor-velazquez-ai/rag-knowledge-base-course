"""rag-5-3: insertar, validar, activar y retirar sin borrar primero."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT
from rag_course.db import database_url, server_info
from rag_course.generation.demo_support import emit_capture
from rag_course.ingestion.index import reconcile_cached_index
from rag_course.manifests import sha256_file
from rag_course.security.corpus_view import chunks_for_document, load_chunks

LESSON_ID = "rag-5-3"
DOCUMENT_ID = "NSH-IT-220"
SCHEMA = "northstar_health"
UPDATE_PATH = DATA_ROOT / "updates" / "NSH-IT-220-2026.3.json"
REVISION_TABLE = "update_demo_revisions"
CHUNK_TABLE = "update_demo_chunks"


@dataclass(frozen=True)
class UpdateInputs:
    old_revision: str
    old_chunk_ids: tuple[str, ...]
    new_revision: str
    new_chunks: tuple[dict[str, Any], ...]
    vectors: np.ndarray
    embedding_model: str
    embedding_dimensions: int
    embedding_request_hash: str
    embedding_sha256: str
    revision_evidence: tuple[dict[str, Any], ...]

    @property
    def new_chunk_ids(self) -> tuple[str, ...]:
        return tuple(str(chunk["chunk_id"]) for chunk in self.new_chunks)


def _raw_uri(connection_url: str) -> str:
    return connection_url.replace("postgresql+psycopg://", "postgresql://", 1)


def load_update_inputs() -> UpdateInputs:
    chunks, _ = load_chunks()
    current = chunks_for_document(chunks, DOCUMENT_ID, tenant_id="northstar-health")
    revisions = {str(chunk["metadata"]["revision"]) for chunk in current}
    if not current or len(revisions) != 1:
        raise AssertionError("la revisión base de NSH-IT-220 no es única")

    update = json.loads(UPDATE_PATH.read_text(encoding="utf-8"))
    manifest = json.loads(
        (ARTIFACTS_ROOT / "embeddings" / "manifest.json").read_text(encoding="utf-8")
    )
    group = manifest["groups"]["update"]
    vector_path = ARTIFACTS_ROOT.parent / group["path"]
    if sha256_file(vector_path) != group["sha256"]:
        raise AssertionError("el hash de update.npy no coincide con el manifest")
    vectors = np.load(vector_path, allow_pickle=False)
    update_chunks = tuple(update["chunks"])
    update_ids = tuple(str(chunk["chunk_id"]) for chunk in update_chunks)
    cached_ids = tuple(str(entry["id"]) for entry in group["entries"])
    if update_ids != cached_ids or vectors.shape != (len(update_ids), manifest["dimensions"]):
        raise AssertionError("la revisión y su caché de embeddings no coinciden")

    old = next(chunk for chunk in current if "within 72 hours" in chunk["page_content"])
    new = next(chunk for chunk in update_chunks if "within 48 hours" in chunk["page_content"])

    def evidence(chunk: dict[str, Any], *, nested_id: bool) -> dict[str, Any]:
        metadata = chunk["metadata"]
        return {
            "chunk_id": str(metadata["chunk_id"] if nested_id else chunk["chunk_id"]),
            "document_id": str(metadata["document_id"]),
            "revision": str(metadata["revision"]),
            "page_start": int(metadata["page_start"]),
            "page_end": int(metadata["page_end"]),
            "text": str(chunk["page_content"]),
        }

    return UpdateInputs(
        old_revision=revisions.pop(),
        old_chunk_ids=tuple(str(chunk["metadata"]["chunk_id"]) for chunk in current),
        new_revision=str(update["revision"]),
        new_chunks=update_chunks,
        vectors=vectors,
        embedding_model=str(manifest["model"]),
        embedding_dimensions=int(manifest["dimensions"]),
        embedding_request_hash=str(manifest["request_hash"]),
        embedding_sha256=str(group["sha256"]),
        revision_evidence=(evidence(old, nested_id=True), evidence(new, nested_id=False)),
    )


def _prepare_tables(connection: psycopg.Connection[Any], inputs: UpdateInputs) -> None:
    with connection.transaction():
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {SCHEMA}.{REVISION_TABLE} (
                document_id text NOT NULL,
                revision text NOT NULL,
                state text NOT NULL CHECK (state IN ('staged', 'active', 'retired')),
                expected_chunks integer NOT NULL CHECK (expected_chunks > 0),
                validated boolean NOT NULL DEFAULT false,
                PRIMARY KEY (document_id, revision)
            )
            """
        )
        connection.execute(
            f"""
            CREATE UNIQUE INDEX IF NOT EXISTS {REVISION_TABLE}_one_active
            ON {SCHEMA}.{REVISION_TABLE} (document_id)
            WHERE state = 'active'
            """
        )
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {SCHEMA}.{CHUNK_TABLE} (
                chunk_id text PRIMARY KEY,
                document_id text NOT NULL,
                revision text NOT NULL,
                content text NOT NULL,
                embedding vector({inputs.embedding_dimensions}) NOT NULL,
                metadata jsonb NOT NULL,
                state text NOT NULL CHECK (state IN ('staged', 'active', 'retired')),
                FOREIGN KEY (document_id, revision)
                    REFERENCES {SCHEMA}.{REVISION_TABLE} (document_id, revision)
                    ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            f"DELETE FROM {SCHEMA}.{CHUNK_TABLE} WHERE document_id = %s",
            (DOCUMENT_ID,),
        )
        connection.execute(
            f"DELETE FROM {SCHEMA}.{REVISION_TABLE} WHERE document_id = %s",
            (DOCUMENT_ID,),
        )
        connection.execute(
            f"""
            INSERT INTO {SCHEMA}.{REVISION_TABLE}
                (document_id, revision, state, expected_chunks, validated)
            VALUES (%s, %s, 'active', %s, true)
            """,
            (DOCUMENT_ID, inputs.old_revision, len(inputs.old_chunk_ids)),
        )


def _insert_staged(connection: psycopg.Connection[Any], inputs: UpdateInputs) -> None:
    """Commit de insert antes del fallo para simular una caída real del proceso."""
    with connection.transaction():
        connection.execute(
            f"""
            INSERT INTO {SCHEMA}.{REVISION_TABLE}
                (document_id, revision, state, expected_chunks, validated)
            VALUES (%s, %s, 'staged', %s, false)
            ON CONFLICT (document_id, revision) DO UPDATE SET
                state = 'staged', expected_chunks = EXCLUDED.expected_chunks, validated = false
            """,
            (DOCUMENT_ID, inputs.new_revision, len(inputs.new_chunks)),
        )
        for chunk, vector in zip(inputs.new_chunks, inputs.vectors, strict=True):
            connection.execute(
                f"""
                INSERT INTO {SCHEMA}.{CHUNK_TABLE}
                    (chunk_id, document_id, revision, content, embedding, metadata, state)
                VALUES (%s, %s, %s, %s, %s, %s, 'staged')
                ON CONFLICT (chunk_id) DO UPDATE SET
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    metadata = EXCLUDED.metadata,
                    state = 'staged'
                """,
                (
                    chunk["chunk_id"],
                    DOCUMENT_ID,
                    inputs.new_revision,
                    chunk["page_content"],
                    vector,
                    Jsonb(chunk["metadata"]),
                ),
            )


def _active_state(connection: psycopg.Connection[Any], inputs: UpdateInputs) -> dict[str, Any]:
    rows = connection.execute(
        f"""
        SELECT revision, state, expected_chunks, validated
        FROM {SCHEMA}.{REVISION_TABLE}
        WHERE document_id = %s
        ORDER BY revision
        """,
        (DOCUMENT_ID,),
    ).fetchall()
    active = [row[0] for row in rows if row[1] == "active"]
    if len(active) != 1:
        raise AssertionError("debe existir exactamente una revisión activa")
    revision = str(active[0])
    if revision == inputs.old_revision:
        served = list(inputs.old_chunk_ids)
    else:
        served = [
            row[0]
            for row in connection.execute(
                f"""
                SELECT chunk_id FROM {SCHEMA}.{CHUNK_TABLE}
                WHERE document_id = %s AND revision = %s AND state = 'active'
                ORDER BY chunk_id
                """,
                (DOCUMENT_ID, revision),
            ).fetchall()
        ]
    return {
        "active_revision": revision,
        "active_revision_count": len(active),
        "served_chunk_ids": served,
        "states": [
            {
                "revision": row[0],
                "state": row[1],
                "expected_chunks": row[2],
                "validated": row[3],
            }
            for row in rows
        ],
    }


def _resume_and_activate(
    connection: psycopg.Connection[Any], inputs: UpdateInputs
) -> dict[str, Any]:
    with connection.transaction():
        validation = connection.execute(
            f"""
            SELECT count(*), count(DISTINCT chunk_id),
                   min(vector_dims(embedding)), max(vector_dims(embedding)),
                   bool_and(metadata->>'revision' = %s),
                   bool_and(metadata->>'document_id' = %s)
            FROM {SCHEMA}.{CHUNK_TABLE}
            WHERE document_id = %s AND revision = %s AND state = 'staged'
            """,
            (inputs.new_revision, DOCUMENT_ID, DOCUMENT_ID, inputs.new_revision),
        ).fetchone()
        expected = len(inputs.new_chunks)
        if validation != (
            expected,
            expected,
            inputs.embedding_dimensions,
            inputs.embedding_dimensions,
            True,
            True,
        ):
            raise AssertionError(f"validación staged falló: {validation}")
        ids = tuple(
            row[0]
            for row in connection.execute(
                f"""
                SELECT chunk_id FROM {SCHEMA}.{CHUNK_TABLE}
                WHERE document_id = %s AND revision = %s
                ORDER BY chunk_id
                """,
                (DOCUMENT_ID, inputs.new_revision),
            ).fetchall()
        )
        if set(ids) != set(inputs.new_chunk_ids):
            raise AssertionError("los IDs staged no coinciden con el manifest congelado")

        connection.execute(
            f"""
            UPDATE {SCHEMA}.{REVISION_TABLE}
            SET validated = true
            WHERE document_id = %s AND revision = %s AND state = 'staged'
            """,
            (DOCUMENT_ID, inputs.new_revision),
        )
        connection.execute(
            f"""
            UPDATE {SCHEMA}.{REVISION_TABLE}
            SET state = 'retired'
            WHERE document_id = %s AND state = 'active'
            """,
            (DOCUMENT_ID,),
        )
        connection.execute(
            f"""
            UPDATE {SCHEMA}.{REVISION_TABLE}
            SET state = 'active'
            WHERE document_id = %s AND revision = %s AND validated = true
            """,
            (DOCUMENT_ID, inputs.new_revision),
        )
        connection.execute(
            f"""
            UPDATE {SCHEMA}.{CHUNK_TABLE}
            SET state = 'active'
            WHERE document_id = %s AND revision = %s
            """,
            (DOCUMENT_ID, inputs.new_revision),
        )
        active_count = connection.execute(
            f"""
            SELECT count(*) FROM {SCHEMA}.{REVISION_TABLE}
            WHERE document_id = %s AND state = 'active'
            """,
            (DOCUMENT_ID,),
        ).fetchone()[0]
        if active_count != 1:
            raise AssertionError("la activación produjo hueco o mezcla")
    return {
        "validated_rows": expected,
        "vector_dimensions": inputs.embedding_dimensions,
        "activated_revision": inputs.new_revision,
        "retired_revision": inputs.old_revision,
    }


def run_update_transaction(connection_url: str) -> dict[str, Any]:
    """Ejecuta el ciclo real y deja tablas demo idempotentes, sin tocar las 87 filas base."""
    inputs = load_update_inputs()
    before = reconcile_cached_index(connection_url)
    with psycopg.connect(_raw_uri(connection_url)) as connection:
        register_vector(connection)
        _prepare_tables(connection, inputs)
        _insert_staged(connection, inputs)
        fault = "injected_after_insert"
        try:
            raise RuntimeError(fault)
        except RuntimeError as error:
            if str(error) != fault:
                raise
        after_failure = _active_state(connection, inputs)
        if after_failure["active_revision"] != inputs.old_revision:
            raise AssertionError("el fallo dejó un hueco de servicio")
        resume = _resume_and_activate(connection, inputs)
        after_resume = _active_state(connection, inputs)
        orphans = connection.execute(
            f"""
            SELECT count(*) FROM {SCHEMA}.{CHUNK_TABLE} AS chunks
            LEFT JOIN {SCHEMA}.{REVISION_TABLE} AS revisions
              ON revisions.document_id = chunks.document_id
             AND revisions.revision = chunks.revision
            WHERE revisions.revision IS NULL
            """
        ).fetchone()[0]
    after = reconcile_cached_index(connection_url)
    if before != after or after["reconciled_rows"] != 87:
        raise AssertionError("la demo alteró la reconciliación de las 87 filas base")
    served = set(after_resume["served_chunk_ids"])
    if served != set(inputs.new_chunk_ids) or served.intersection(inputs.old_chunk_ids):
        raise AssertionError("la revisión activa mezcla chunks antiguos y nuevos")
    return {
        "status": "completed",
        "fault_injected": fault,
        "after_failure": after_failure,
        "resume": resume,
        "after_resume": after_resume,
        "orphan_ids": orphans,
        "base_reconciliation_before": before,
        "base_reconciliation_after": after,
        "revision_evidence": list(inputs.revision_evidence),
        "frozen_update_path": str(UPDATE_PATH),
        "frozen_update_chunk_ids": list(inputs.new_chunk_ids),
        "update_embedding_sha256": inputs.embedding_sha256,
        "embedding_dimensions": inputs.embedding_dimensions,
        "embedding_request_hash": inputs.embedding_request_hash,
        "embedding_api_calls": 0,
        "idempotent_reset_scope": DOCUMENT_ID,
    }


def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    connection_url = database_url()
    transaction = run_update_transaction(connection_url)
    database = server_info()
    after_failure = transaction["after_failure"]
    after_resume = transaction["after_resume"]
    lines = [
        ("bold", "rag-5-3 · Actualizar sin borrar primero"),
        (
            "yellow",
            f"insert 2026.3 → fallo inyectado → sigue sirviendo {after_failure['active_revision']}",
        ),
        (
            "green",
            "reanudar → validar 2 chunks → activar 2026.3 → retirar 2026.2",
        ),
        (
            None,
            f"revisiones activas: {after_resume['active_revision_count']} · "
            f"IDs huérfanos: {transaction['orphan_ids']} · mezcla: 0",
        ),
        (None, "filas base reconciliadas: 87/87 · nuevas llamadas OpenAI: 0"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={"update-transaction.json": transaction},
        key_values={
            "status": "completed",
            "servable_after_failure": after_failure["active_revision"],
            "active_after_resume": after_resume["active_revision"],
            "active_revisions": after_resume["active_revision_count"],
            "orphan_ids": transaction["orphan_ids"],
            "mixed_revision_chunks": 0,
            "base_rows_reconciled": 87,
            "new_openai_calls": 0,
        },
        duration_seconds=time.perf_counter() - started,
        provider="openai",
        model_id=load_update_inputs().embedding_model,
        run_extra={
            "database": database,
            "embedding_cache_only": True,
            "new_openai_calls": 0,
            "documented_failure": False,
        },
    )


if __name__ == "__main__":
    main()
