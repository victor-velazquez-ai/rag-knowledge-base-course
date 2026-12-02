"""rag-5-3: insertar, validar, activar y retirar en PostgreSQL."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT, PROJECT_ROOT
from rag_course.db import database_url, server_info
from rag_course.generation.demo_support import capture_guard, emit_capture
from rag_course.ingestion.index import TABLE_NAME, reconcile_cached_index
from rag_course.manifests import sha256_file
from rag_course.security.corpus_view import chunks_for_document, load_chunks
from rag_course.security.revisions import InjectedRevisionFault
from rag_course.security.tenancy import TENANT_SCHEMAS

from ._group3_postgres import raw_psycopg_uri

LESSON_ID = "rag-5-3"
REVISION_TABLE = "update_demo_revisions"
CHUNK_TABLE = "update_demo_chunks"


def _update_chunk_id(chunk: dict[str, Any]) -> str:
    return str(chunk.get("chunk_id") or chunk["metadata"]["chunk_id"])


@dataclass(frozen=True)
class UpdateInputs:
    update_path: Path
    tenant_id: str
    schema: str
    document_id: str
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
        return tuple(_update_chunk_id(chunk) for chunk in self.new_chunks)


def _update_path() -> Path:
    paths = sorted((DATA_ROOT / "updates").glob("*.json"))
    if len(paths) != 1:
        raise FileNotFoundError(
            "rag-5-3 exige exactamente un fixture JSON canónico en data/updates."
        )
    return paths[0]


def _active_revision(chunks: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    by_revision: dict[str, list[dict[str, Any]]] = {}
    explicit_active: set[str] = set()
    for chunk in chunks:
        metadata = chunk["metadata"]
        revision = str(metadata["revision"])
        by_revision.setdefault(revision, []).append(chunk)
        state = str(
            metadata.get("revision_state")
            or metadata.get("revision_status")
            or metadata.get("lifecycle_state")
            or metadata.get("status")
            or ""
        ).casefold()
        if state in {"active", "current"} or metadata.get("is_active") is True:
            explicit_active.add(revision)
    if len(by_revision) == 1:
        revision = next(iter(by_revision))
        return revision, by_revision[revision]
    if len(explicit_active) != 1:
        raise AssertionError(
            "El corpus tiene varias revisiones; debe marcar exactamente una como active."
        )
    revision = explicit_active.pop()
    return revision, by_revision[revision]


def _evidence_pair(
    old_chunks: list[dict[str, Any]],
    new_chunks: tuple[dict[str, Any], ...],
) -> tuple[dict[str, Any], dict[str, Any]]:
    def section(chunk: dict[str, Any]) -> tuple[str, ...]:
        value = chunk["metadata"].get("section_path", ())
        return tuple(value) if isinstance(value, list) else (str(value),)

    pairs = [
        (1.0, old, new)
        for old in old_chunks
        for new in new_chunks
        if section(old)
        and section(old) == section(new)
        and old["page_content"] != new["page_content"]
    ]
    if not pairs:
        stopwords = {"and", "the", "to", "a", "an", "of", "in", "for", "is"}

        def content_tokens(chunk: dict[str, Any]) -> set[str]:
            return {
                token
                for token in re.findall(
                    r"[a-z0-9]+(?:-[a-z0-9]+)*", chunk["page_content"].casefold()
                )
                if token not in stopwords
            }

        for old in old_chunks:
            old_tokens = content_tokens(old)
            for new in new_chunks:
                new_tokens = content_tokens(new)
                overlap = old_tokens.intersection(new_tokens)
                if len(overlap) < 2 or old["page_content"] == new["page_content"]:
                    continue
                score = len(overlap) / max(1, len(old_tokens.union(new_tokens)))
                pairs.append((score, old, new))
    if not pairs:
        raise AssertionError(
            "El fixture de actualización no contiene una sección comparable entre revisiones."
        )
    pairs.sort(
        key=lambda item: (
            -item[0],
            str(item[1]["metadata"]["chunk_id"]),
            str(item[2]["metadata"]["chunk_id"]),
        )
    )
    return pairs[0][1], pairs[0][2]


def load_update_inputs() -> UpdateInputs:
    update_path = _update_path()
    update = json.loads(update_path.read_text(encoding="utf-8"))
    document_id = str(update["document_id"])
    new_revision = str(update["revision"])
    update_chunks = tuple(update["chunks"])
    tenant_ids = {str(chunk["metadata"]["tenant_id"]) for chunk in update_chunks}
    if len(tenant_ids) != 1:
        raise AssertionError("El update debe pertenecer a un solo tenant.")
    tenant_id = tenant_ids.pop()
    schema = TENANT_SCHEMAS[tenant_id]

    chunks, _ = load_chunks()
    current = chunks_for_document(chunks, document_id, tenant_id=tenant_id)
    if not current:
        raise AssertionError(f"El corpus no contiene la base de {document_id}.")
    old_revision, old_chunks = _active_revision(current)
    if old_revision == new_revision:
        raise AssertionError("La revisión nueva debe ser distinta de la activa.")

    manifest = json.loads(
        (ARTIFACTS_ROOT / "embeddings" / "manifest.json").read_text(encoding="utf-8")
    )
    groups = manifest["groups"]
    group = groups.get("update") or groups.get("updates")
    if not group:
        raise AssertionError("El manifest no contiene el grupo update.")
    vector_path = PROJECT_ROOT / str(group["path"])
    if sha256_file(vector_path) != group["sha256"]:
        raise AssertionError("El hash del embedding update no coincide con el manifest.")
    vectors = np.load(vector_path, allow_pickle=False)
    update_ids = tuple(_update_chunk_id(chunk) for chunk in update_chunks)
    cached_ids = tuple(
        str(entry["id"]) for entry in sorted(group["entries"], key=lambda item: item["index"])
    )
    if update_ids != cached_ids or vectors.shape != (
        len(update_ids),
        int(manifest["dimensions"]),
    ):
        raise AssertionError("La revisión y su caché de embeddings no coinciden.")

    old_evidence, new_evidence = _evidence_pair(old_chunks, update_chunks)

    def evidence(chunk: dict[str, Any]) -> dict[str, Any]:
        metadata = chunk["metadata"]
        return {
            "chunk_id": str(metadata["chunk_id"]),
            "document_id": str(metadata["document_id"]),
            "revision": str(metadata["revision"]),
            "page_start": int(metadata["page_start"]),
            "page_end": int(metadata["page_end"]),
            "section_path": metadata.get("section_path", []),
            "text": str(chunk["page_content"]),
        }

    return UpdateInputs(
        update_path=update_path,
        tenant_id=tenant_id,
        schema=schema,
        document_id=document_id,
        old_revision=old_revision,
        old_chunk_ids=tuple(str(chunk["metadata"]["chunk_id"]) for chunk in old_chunks),
        new_revision=new_revision,
        new_chunks=update_chunks,
        vectors=vectors,
        embedding_model=str(manifest["model"]),
        embedding_dimensions=int(manifest["dimensions"]),
        embedding_request_hash=str(manifest["request_hash"]),
        embedding_sha256=str(group["sha256"]),
        revision_evidence=(evidence(old_evidence), evidence(new_evidence)),
    )


def _prepare_tables(connection: psycopg.Connection[Any], inputs: UpdateInputs) -> None:
    schema = inputs.schema
    with connection.transaction():
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {schema}.{REVISION_TABLE} (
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
            ON {schema}.{REVISION_TABLE} (document_id)
            WHERE state = 'active'
            """
        )
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {schema}.{CHUNK_TABLE} (
                chunk_id text PRIMARY KEY,
                document_id text NOT NULL,
                revision text NOT NULL,
                content text NOT NULL,
                embedding vector({inputs.embedding_dimensions}) NOT NULL,
                metadata jsonb NOT NULL,
                state text NOT NULL CHECK (state IN ('staged', 'active', 'retired')),
                FOREIGN KEY (document_id, revision)
                    REFERENCES {schema}.{REVISION_TABLE} (document_id, revision)
                    ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            f"DELETE FROM {schema}.{CHUNK_TABLE} WHERE document_id = %s",
            (inputs.document_id,),
        )
        connection.execute(
            f"DELETE FROM {schema}.{REVISION_TABLE} WHERE document_id = %s",
            (inputs.document_id,),
        )
        connection.execute(
            f"""
            INSERT INTO {schema}.{REVISION_TABLE}
                (document_id, revision, state, expected_chunks, validated)
            VALUES (%s, %s, 'active', %s, true)
            """,
            (inputs.document_id, inputs.old_revision, len(inputs.old_chunk_ids)),
        )
        connection.execute(
            f"""
            INSERT INTO {schema}.{CHUNK_TABLE}
                (chunk_id, document_id, revision, content, embedding, metadata, state)
            SELECT
                langchain_id,
                langchain_metadata->>'document_id',
                langchain_metadata->>'revision',
                content,
                embedding,
                langchain_metadata,
                'active'
            FROM {schema}.{TABLE_NAME}
            WHERE langchain_metadata->>'tenant_id' = %s
              AND langchain_metadata->>'document_id' = %s
              AND langchain_metadata->>'revision' = %s
              AND langchain_id = ANY(%s)
            """,
            (
                inputs.tenant_id,
                inputs.document_id,
                inputs.old_revision,
                list(inputs.old_chunk_ids),
            ),
        )
        inserted = connection.execute(
            f"""
            SELECT count(*) FROM {schema}.{CHUNK_TABLE}
            WHERE document_id = %s AND revision = %s AND state = 'active'
            """,
            (inputs.document_id, inputs.old_revision),
        ).fetchone()[0]
        if inserted != len(inputs.old_chunk_ids):
            raise AssertionError(
                f"Postgres sembró {inserted}/{len(inputs.old_chunk_ids)} chunks activos."
            )


def _insert_staged(connection: psycopg.Connection[Any], inputs: UpdateInputs) -> None:
    """El insert se confirma antes de simular la caída del proceso."""
    schema = inputs.schema
    with connection.transaction():
        connection.execute(
            f"""
            INSERT INTO {schema}.{REVISION_TABLE}
                (document_id, revision, state, expected_chunks, validated)
            VALUES (%s, %s, 'staged', %s, false)
            ON CONFLICT (document_id, revision) DO UPDATE SET
                state = 'staged', expected_chunks = EXCLUDED.expected_chunks,
                validated = false
            """,
            (inputs.document_id, inputs.new_revision, len(inputs.new_chunks)),
        )
        for chunk, vector in zip(inputs.new_chunks, inputs.vectors, strict=True):
            connection.execute(
                f"""
                INSERT INTO {schema}.{CHUNK_TABLE}
                    (chunk_id, document_id, revision, content, embedding, metadata, state)
                VALUES (%s, %s, %s, %s, %s, %s, 'staged')
                ON CONFLICT (chunk_id) DO UPDATE SET
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    metadata = EXCLUDED.metadata,
                    state = 'staged'
                """,
                (
                    _update_chunk_id(chunk),
                    inputs.document_id,
                    inputs.new_revision,
                    chunk["page_content"],
                    vector,
                    Jsonb(chunk["metadata"]),
                ),
            )


def _service_state(connection: psycopg.Connection[Any], inputs: UpdateInputs) -> dict[str, Any]:
    schema = inputs.schema
    rows = connection.execute(
        f"""
        SELECT revision, state, expected_chunks, validated
        FROM {schema}.{REVISION_TABLE}
        WHERE document_id = %s
        ORDER BY revision
        """,
        (inputs.document_id,),
    ).fetchall()
    active = [str(row[0]) for row in rows if row[1] == "active"]
    if len(active) != 1:
        raise AssertionError("Debe existir exactamente una revisión activa.")
    served_rows = connection.execute(
        f"""
        SELECT chunks.chunk_id, chunks.revision
        FROM {schema}.{CHUNK_TABLE} AS chunks
        JOIN {schema}.{REVISION_TABLE} AS revisions
          ON revisions.document_id = chunks.document_id
         AND revisions.revision = chunks.revision
        WHERE chunks.document_id = %s
          AND chunks.state = 'active'
          AND revisions.state = 'active'
        ORDER BY chunks.chunk_id
        """,
        (inputs.document_id,),
    ).fetchall()
    return {
        "active_revision": active[0],
        "active_revision_count": len(active),
        "served_chunk_ids": [str(row[0]) for row in served_rows],
        "served_revisions": sorted({str(row[1]) for row in served_rows}),
        "states": [
            {
                "revision": str(row[0]),
                "state": str(row[1]),
                "expected_chunks": int(row[2]),
                "validated": bool(row[3]),
            }
            for row in rows
        ],
    }


def _resume_and_activate(
    connection: psycopg.Connection[Any], inputs: UpdateInputs
) -> dict[str, Any]:
    schema = inputs.schema
    with connection.transaction():
        validation = connection.execute(
            f"""
            SELECT count(*), count(DISTINCT chunk_id),
                   min(vector_dims(embedding)), max(vector_dims(embedding)),
                   bool_and(metadata->>'revision' = %s),
                   bool_and(metadata->>'document_id' = %s)
            FROM {schema}.{CHUNK_TABLE}
            WHERE document_id = %s AND revision = %s AND state = 'staged'
            """,
            (
                inputs.new_revision,
                inputs.document_id,
                inputs.document_id,
                inputs.new_revision,
            ),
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
            raise AssertionError(f"Validación staged falló: {validation}")
        ids = tuple(
            row[0]
            for row in connection.execute(
                f"""
                SELECT chunk_id FROM {schema}.{CHUNK_TABLE}
                WHERE document_id = %s AND revision = %s
                ORDER BY chunk_id
                """,
                (inputs.document_id, inputs.new_revision),
            ).fetchall()
        )
        if set(ids) != set(inputs.new_chunk_ids):
            raise AssertionError("Los IDs staged no coinciden con el manifest congelado.")

        connection.execute(
            f"""
            UPDATE {schema}.{REVISION_TABLE}
            SET validated = true
            WHERE document_id = %s AND revision = %s AND state = 'staged'
            """,
            (inputs.document_id, inputs.new_revision),
        )
        connection.execute(
            f"""
            UPDATE {schema}.{CHUNK_TABLE}
            SET state = 'retired'
            WHERE document_id = %s AND state = 'active'
            """,
            (inputs.document_id,),
        )
        connection.execute(
            f"""
            UPDATE {schema}.{REVISION_TABLE}
            SET state = 'retired'
            WHERE document_id = %s AND state = 'active'
            """,
            (inputs.document_id,),
        )
        connection.execute(
            f"""
            UPDATE {schema}.{REVISION_TABLE}
            SET state = 'active'
            WHERE document_id = %s AND revision = %s AND validated = true
            """,
            (inputs.document_id, inputs.new_revision),
        )
        connection.execute(
            f"""
            UPDATE {schema}.{CHUNK_TABLE}
            SET state = 'active'
            WHERE document_id = %s AND revision = %s
            """,
            (inputs.document_id, inputs.new_revision),
        )
        active_count = connection.execute(
            f"""
            SELECT count(*) FROM {schema}.{REVISION_TABLE}
            WHERE document_id = %s AND state = 'active'
            """,
            (inputs.document_id,),
        ).fetchone()[0]
        if active_count != 1:
            raise AssertionError("La activación produjo hueco o mezcla.")
    return {
        "validated_rows": expected,
        "vector_dimensions": inputs.embedding_dimensions,
        "activated_revision": inputs.new_revision,
        "retired_revision": inputs.old_revision,
    }


def active_revision_from_postgres(connection_url: str) -> dict[str, Any]:
    inputs = load_update_inputs()
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        state = _service_state(connection, inputs)
    return {
        "schema": inputs.schema,
        "table": REVISION_TABLE,
        "document_id": inputs.document_id,
        **state,
    }


def run_update_transaction(connection_url: str) -> dict[str, Any]:
    """Ejecuta el ciclo real sin alterar las filas canónicas de PGVectorStore."""
    inputs = load_update_inputs()
    before = reconcile_cached_index(connection_url)
    with psycopg.connect(raw_psycopg_uri(connection_url)) as connection:
        register_vector(connection)
        _prepare_tables(connection, inputs)
        _insert_staged(connection, inputs)
        fault = "fault_after_insert"
        try:
            raise InjectedRevisionFault(fault)
        except InjectedRevisionFault as error:
            if str(error) != fault:
                raise
        after_failure = _service_state(connection, inputs)
        if after_failure["active_revision"] != inputs.old_revision:
            raise AssertionError("El fallo dejó un hueco de servicio.")
        if after_failure["served_revisions"] != [inputs.old_revision]:
            raise AssertionError("El servicio mezcló staged y active tras el fallo.")
        resume = _resume_and_activate(connection, inputs)
        after_resume = _service_state(connection, inputs)
        orphans = connection.execute(
            f"""
            SELECT count(*) FROM {inputs.schema}.{CHUNK_TABLE} AS chunks
            LEFT JOIN {inputs.schema}.{REVISION_TABLE} AS revisions
              ON revisions.document_id = chunks.document_id
             AND revisions.revision = chunks.revision
            WHERE chunks.document_id = %s AND revisions.revision IS NULL
            """,
            (inputs.document_id,),
        ).fetchone()[0]
    after = reconcile_cached_index(connection_url)
    if before != after:
        raise AssertionError("La demo alteró las filas canónicas de PGVectorStore.")
    served = set(after_resume["served_chunk_ids"])
    if served != set(inputs.new_chunk_ids) or served.intersection(inputs.old_chunk_ids):
        raise AssertionError("La revisión activa mezcla chunks antiguos y nuevos.")
    return {
        "status": "completed",
        "backend": "postgres",
        "schema": inputs.schema,
        "revision_table": REVISION_TABLE,
        "chunk_table": CHUNK_TABLE,
        "document_id": inputs.document_id,
        "fault_injected": fault,
        "after_failure": after_failure,
        "resume": resume,
        "after_resume": after_resume,
        "orphan_ids": int(orphans),
        "base_reconciliation_before": before,
        "base_reconciliation_after": after,
        "revision_evidence": list(inputs.revision_evidence),
        "frozen_update_path": str(inputs.update_path),
        "frozen_update_chunk_ids": list(inputs.new_chunk_ids),
        "update_embedding_sha256": inputs.embedding_sha256,
        "embedding_dimensions": inputs.embedding_dimensions,
        "embedding_request_hash": inputs.embedding_request_hash,
        "embedding_api_calls": 0,
        "metrics": {
            "chunk_validation_pass_rate": {
                "value": 1.0,
                "n": len(inputs.new_chunks),
            }
        },
        "idempotent_reset_scope": inputs.document_id,
    }


@capture_guard
def main() -> None:
    args = demo_parser(LESSON_ID).parse_args()
    started = time.perf_counter()
    connection_url = database_url()
    transaction = run_update_transaction(connection_url)
    database = server_info()
    inputs = load_update_inputs()
    after_failure = transaction["after_failure"]
    after_resume = transaction["after_resume"]
    reconciled = int(transaction["base_reconciliation_after"]["reconciled_rows"])
    lines = [
        ("bold", "rag-5-3 · Actualizar sin borrar primero"),
        (
            "yellow",
            f"insert {inputs.new_revision} → fallo → sigue sirviendo "
            f"{after_failure['active_revision']}",
        ),
        (
            "green",
            f"reanudar → validar {len(inputs.new_chunks)} chunks → activar "
            f"{inputs.new_revision} → retirar {inputs.old_revision}",
        ),
        (
            None,
            f"revisiones activas: {after_resume['active_revision_count']} · "
            f"IDs huérfanos: {transaction['orphan_ids']} · mezcla: 0",
        ),
        (None, f"validación de chunks: 1.000 (n={len(inputs.new_chunks)})"),
        (None, f"filas base reconciliadas: {reconciled}/{reconciled} · OpenAI: 0"),
    ]
    emit_capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        artifacts={"update-transaction.json": transaction},
        key_values={
            "backend": "postgres",
            "status": "completed",
            "servable_after_failure": after_failure["active_revision"],
            "active_after_resume": after_resume["active_revision"],
            "active_revisions": after_resume["active_revision_count"],
            "orphan_ids": transaction["orphan_ids"],
            "mixed_revision_chunks": 0,
            "chunk_validation_pass_rate": 1.0,
            "chunk_validation_n": len(inputs.new_chunks),
            "base_rows_reconciled": reconciled,
            "new_openai_calls": 0,
        },
        duration_seconds=time.perf_counter() - started,
        provider="openai",
        model_id=inputs.embedding_model,
        run_extra={
            "database": database,
            "embedding_cache_only": True,
            "new_openai_calls": 0,
        },
    )


if __name__ == "__main__":
    main()
