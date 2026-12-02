"""Carga PGVectorStore desde caché y reconcilia contenido, metadatos y vector."""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import psycopg
from langchain_core.embeddings import Embeddings
from langchain_postgres import PGEngine, PGVectorStore

from rag_course.config import ARTIFACTS_ROOT, OPENAI_EMBEDDING_DIMENSIONS
from rag_course.manifests import sha256_file, sha256_text

from .chunk import ChunkRecord, load_chunks

TABLE_NAME = "knowledge_chunks"
ID_COLUMN = {"name": "langchain_id", "data_type": "TEXT", "nullable": False}
TENANT_SCHEMAS = {
    "northstar-health": "northstar_health",
    "pinebridge-care": "pinebridge_care",
}


@dataclass(frozen=True)
class CachedIndexData:
    chunks: tuple[ChunkRecord, ...]
    vectors: np.ndarray
    manifest: dict[str, Any]


class CacheOnlyEmbeddings(Embeddings):
    """Evita cualquier API; solo resuelve textos presentes en el manifest."""

    def __init__(self, by_text_hash: dict[str, list[float]]):
        self.by_text_hash = by_text_hash

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._one(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._one(text)

    def _one(self, text: str) -> list[float]:
        try:
            return self.by_text_hash[sha256_text(text)]
        except KeyError:
            raise RuntimeError("Texto ausente del caché; no se permite llamar una API.") from None


def load_cached_chunks_and_embeddings(
    *, embeddings_root: str | Path | None = None
) -> CachedIndexData:
    root = Path(embeddings_root or ARTIFACTS_ROOT / "embeddings")
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    group = manifest["groups"]["chunks"]
    vector_path = ARTIFACTS_ROOT.parent / group["path"]
    if sha256_file(vector_path) != group["sha256"]:
        raise RuntimeError("Hash inválido para chunks.npy.")
    chunks = tuple(load_chunks())
    vectors = np.load(vector_path, allow_pickle=False)
    if vectors.shape != (len(chunks), OPENAI_EMBEDDING_DIMENSIONS):
        raise RuntimeError(f"Shape de embeddings inesperado: {vectors.shape}")
    for entry, chunk in zip(group["entries"], chunks, strict=True):
        if entry["id"] != chunk.chunk_id or entry["text_sha256"] != sha256_text(chunk.embed_text):
            raise RuntimeError(f"Manifest de embedding no coincide: {chunk.chunk_id}")
    return CachedIndexData(chunks, vectors, manifest)


def _raw_uri(connection_url: str) -> str:
    return connection_url.replace("postgresql+psycopg://", "postgresql://", 1)


def _ensure_text_id_contract(connection_url: str) -> set[str]:
    """Reemplaza solo la tabla vacía creada con el UUID default de LangChain."""
    compatible: set[str] = set()
    with psycopg.connect(_raw_uri(connection_url), autocommit=True) as connection:
        for schema in TENANT_SCHEMAS.values():
            row = connection.execute(
                """
                SELECT data_type
                FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s AND column_name = %s
                """,
                (schema, TABLE_NAME, ID_COLUMN["name"]),
            ).fetchone()
            if row is None:
                continue
            if row[0] == "text":
                compatible.add(schema)
                continue
            count = connection.execute(
                f'SELECT count(*) FROM "{schema}"."{TABLE_NAME}"'
            ).fetchone()[0]
            if count:
                raise RuntimeError(
                    f"{schema}.{TABLE_NAME} usa ID {row[0]} y contiene {count} filas; "
                    "no se reemplaza automáticamente."
                )
            connection.execute(f'DROP TABLE "{schema}"."{TABLE_NAME}"')
    return compatible


def initialize_stores(connection_url: str, data: CachedIndexData) -> dict[str, PGVectorStore]:
    if os.name == "nt":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    existing = _ensure_text_id_contract(connection_url)
    engine = PGEngine.from_connection_string(url=connection_url)
    cache_embeddings = CacheOnlyEmbeddings(
        {
            sha256_text(chunk.embed_text): vector.astype(float).tolist()
            for chunk, vector in zip(data.chunks, data.vectors, strict=True)
        }
    )
    stores: dict[str, PGVectorStore] = {}
    for schema in TENANT_SCHEMAS.values():
        if schema not in existing:
            engine.init_vectorstore_table(
                table_name=TABLE_NAME,
                vector_size=OPENAI_EMBEDDING_DIMENSIONS,
                schema_name=schema,
                id_column=dict(ID_COLUMN),
                overwrite_existing=False,
            )
        stores[schema] = PGVectorStore.create_sync(
            engine=engine,
            embedding_service=cache_embeddings,
            table_name=TABLE_NAME,
            schema_name=schema,
        )
    with psycopg.connect(_raw_uri(connection_url), autocommit=True) as connection:
        for schema in TENANT_SCHEMAS.values():
            connection.execute(
                f'ALTER TABLE "{schema}"."{TABLE_NAME}" '
                "ADD COLUMN IF NOT EXISTS fts tsvector "
                "GENERATED ALWAYS AS (to_tsvector('english', content)) STORED"
            )
            connection.execute(
                f'CREATE INDEX IF NOT EXISTS "{schema}_{TABLE_NAME}_fts_idx" '
                f'ON "{schema}"."{TABLE_NAME}" USING GIN (fts)'
            )
    return stores


def load_cached_index(connection_url: str) -> dict[str, Any]:
    """Carga solo IDs faltantes mediante `add_embeddings`; costo OpenAI cero."""
    data = load_cached_chunks_and_embeddings()
    stores = initialize_stores(connection_url, data)
    inserted = 0
    with psycopg.connect(_raw_uri(connection_url)) as connection:
        for tenant, schema in TENANT_SCHEMAS.items():
            existing = {
                row[0]
                for row in connection.execute(
                    f'SELECT langchain_id FROM "{schema}"."{TABLE_NAME}"'
                ).fetchall()
            }
            selected = [
                (index, chunk)
                for index, chunk in enumerate(data.chunks)
                if chunk.metadata["tenant_id"] == tenant and chunk.chunk_id not in existing
            ]
            if selected:
                stores[schema].add_embeddings(
                    texts=[chunk.page_content for _, chunk in selected],
                    embeddings=[
                        data.vectors[index].astype(float).tolist() for index, _ in selected
                    ],
                    metadatas=[chunk.metadata for _, chunk in selected],
                    ids=[chunk.chunk_id for _, chunk in selected],
                )
                inserted += len(selected)
    reconciliation = reconcile_cached_index(connection_url, data=data)
    return {"inserted": inserted, **reconciliation}


def _parse_vector(value: str) -> np.ndarray:
    return np.fromstring(value.strip("[]"), sep=",", dtype=np.float32)


def reconcile_cached_index(
    connection_url: str, *, data: CachedIndexData | None = None
) -> dict[str, Any]:
    expected = data or load_cached_chunks_and_embeddings()
    by_id = {
        chunk.chunk_id: (chunk, expected.vectors[index])
        for index, chunk in enumerate(expected.chunks)
    }
    seen: set[str] = set()
    errors: list[str] = []
    with psycopg.connect(_raw_uri(connection_url)) as connection:
        for tenant, schema in TENANT_SCHEMAS.items():
            rows = connection.execute(
                f"SELECT langchain_id, content, langchain_metadata, embedding::text "
                f'FROM "{schema}"."{TABLE_NAME}" ORDER BY langchain_id'
            ).fetchall()
            for row_id, content, metadata, vector_text in rows:
                seen.add(row_id)
                pair = by_id.get(row_id)
                if pair is None:
                    errors.append(f"row inesperada: {row_id}")
                    continue
                chunk, vector = pair
                if metadata["tenant_id"] != tenant or content != chunk.page_content:
                    errors.append(f"contenido/tenant distinto: {row_id}")
                if not np.allclose(_parse_vector(vector_text), vector, rtol=1e-5, atol=1e-6):
                    errors.append(f"vector distinto: {row_id}")
    missing = set(by_id) - seen
    errors.extend(f"row faltante: {row_id}" for row_id in sorted(missing))
    if errors:
        raise RuntimeError("Reconciliación falló: " + "; ".join(errors[:10]))
    return {"expected_rows": len(by_id), "reconciled_rows": len(seen), "errors": []}
