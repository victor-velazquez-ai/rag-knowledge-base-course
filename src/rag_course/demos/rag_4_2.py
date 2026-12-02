"""rag-4-2: construye o reproduce un árbol RAPTOR-style determinista."""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from typing import Any

import psycopg

from rag_course.budget import budgeted_openai_chat, budgeted_openai_embeddings
from rag_course.cli import demo_parser
from rag_course.config import ARTIFACTS_ROOT, OPENAI_CHAT_MODEL
from rag_course.db import database, server_info, wait_for_memory
from rag_course.manifests import write_json
from rag_course.raptor.build import (
    PROMPT_VERSION,
    LeafInput,
    RaptorNode,
    SummaryResult,
    build_tree,
    load_tree_jsonl,
    tree_digest,
    validate_tree,
    write_tree_jsonl,
)
from rag_course.raptor.retrieve import index_tree_postgres
from rag_course.security.tenancy import TENANT_SCHEMAS

from ._group2_postgres import raw_psycopg_uri
from ._group2_runtime import capture, guarded_capture
from ._group2_support import load_chunks, load_embedding_map
from .rag_3_3 import _text_content

LESSON_ID = "rag-4-2"
DOCUMENT_ID = "NSH-OPS-410"
TREE_PATH = ARTIFACTS_ROOT / "raptor" / "tree.jsonl"
BUILD_MANIFEST_PATH = ARTIFACTS_ROOT / "raptor" / "manifest.json"


def _leaf_inputs() -> list[LeafInput]:
    chunks = sorted(
        (
            chunk
            for chunk in load_chunks()
            if chunk.document_id == DOCUMENT_ID and chunk.page_content.strip()
        ),
        key=lambda chunk: (chunk.page_start, chunk.chunk_id),
    )
    embeddings = load_embedding_map()
    return [
        LeafInput(
            chunk_id=chunk.chunk_id,
            document_id=chunk.document_id,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            text=chunk.page_content,
            embedding=embeddings[chunk.chunk_id],
        )
        for chunk in chunks
    ]


def _manual_access() -> tuple[str, list[str]]:
    chunks = [chunk for chunk in load_chunks() if chunk.document_id == DOCUMENT_ID]
    tenants = {chunk.tenant_id for chunk in chunks}
    if len(tenants) != 1:
        raise ValueError("El manual RAPTOR debe pertenecer a un solo tenant.")
    role_sets = [set(chunk.allowed_roles) for chunk in chunks]
    common_roles = sorted(set.intersection(*role_sets)) if role_sets else []
    if not common_roles:
        raise ValueError("El manual RAPTOR no tiene un ACL común válido.")
    return tenants.pop(), common_roles


def _summary_prompt(children: Sequence[RaptorNode], level: int) -> str:
    evidence = [
        {
            "node_id": child.node_id,
            "pages": [page.model_dump() for page in child.source_pages],
            "text": child.text,
        }
        for child in children
    ]
    return (
        "Summarize these fictional internal operations passages for retrieval. Preserve concrete "
        "procedures, dependencies, exceptions, and page relationships. Do not add medical advice. "
        "Return only the concise English summary.\n"
        + json.dumps({"level": level, "children": evidence}, ensure_ascii=False)
    )


def _build_live() -> tuple[list[RaptorNode], dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def summarize(children: Sequence[RaptorNode], level: int) -> SummaryResult:
        result = budgeted_openai_chat(
            _summary_prompt(children, level),
            lesson_id=LESSON_ID,
            max_output_tokens=384,
            lesson_cap_usd=0.08,
        )
        summary = _text_content(result.content).strip()
        if not summary:
            raise ValueError("OpenAI devolvió un resumen vacío.")
        calls.append(
            {
                "level": level,
                "child_ids": [child.node_id for child in children],
                "request_hash": result.request_hash,
                "cache_hit": result.cache_hit,
                "cost_usd": result.cost_usd,
                "model_id": result.model_id,
            }
        )
        return SummaryResult(
            text=summary,
            model_id=result.model_id,
            request_hash=result.request_hash,
            cache_hit=result.cache_hit,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            cost_usd=result.cost_usd,
        )

    embedding_calls: list[dict[str, Any]] = []

    def embed_texts(texts: Sequence[str]) -> list[list[float]]:
        result = budgeted_openai_embeddings(
            texts,
            lesson_id=LESSON_ID,
            lesson_cap_usd=0.08,
        )
        embedding_calls.append(
            {
                "request_hash": result.request_hash,
                "cache_hit": result.cache_hit,
                "text_count": len(texts),
                "cost_usd": result.cost_usd,
            }
        )
        return result.vectors

    nodes = build_tree(
        _leaf_inputs(),
        summarize=summarize,
        embed_texts=embed_texts,
        max_children=4,
    )
    validation = validate_tree(nodes)
    manifest = {
        "algorithm": "RAPTOR-style determinista",
        "clustering": {
            "class": "AgglomerativeClustering",
            "metric": "cosine",
            "linkage": "average",
        },
        "document_id": DOCUMENT_ID,
        "prompt_version": PROMPT_VERSION,
        "model_id": calls[0]["model_id"] if calls else OPENAI_CHAT_MODEL,
        "tree_digest": tree_digest(nodes),
        **validation.model_dump(),
        "openai_cost_usd": round(sum(item["cost_usd"] for item in calls + embedding_calls), 10),
        "summary_calls": calls,
        "embedding_calls": embedding_calls,
    }
    return nodes, manifest


def _load_cached() -> tuple[list[RaptorNode], dict[str, Any]]:
    if not TREE_PATH.exists() or not BUILD_MANIFEST_PATH.exists():
        raise FileNotFoundError("El árbol cacheado no existe; constrúyelo una vez con OpenAI.")
    return (
        load_tree_jsonl(TREE_PATH),
        json.loads(BUILD_MANIFEST_PATH.read_text(encoding="utf-8")),
    )


@guarded_capture(LESSON_ID)
def main() -> None:
    args = demo_parser(LESSON_ID, accepts_provider=True).parse_args()
    if args.provider not in (None, "openai"):
        raise ValueError("Los resúmenes RAPTOR de esta lección usan OpenAI.")
    started = time.perf_counter()
    if args.offline:
        nodes, build_manifest = _load_cached()
        replayed = True
    else:
        wait_for_memory()
        nodes, build_manifest = _build_live()
        TREE_PATH.parent.mkdir(parents=True, exist_ok=True)
        write_tree_jsonl(TREE_PATH, nodes)
        write_json(BUILD_MANIFEST_PATH, build_manifest)
        replayed = all(item["cache_hit"] for item in build_manifest["summary_calls"])
    validation = validate_tree(nodes)
    if build_manifest["tree_digest"] != tree_digest(nodes):
        raise ValueError("El digest del árbol no coincide con el manifest.")
    level_counts = {
        str(level): sum(node.level == level for node in nodes)
        for level in sorted({node.level for node in nodes})
    }
    root = next(node for node in nodes if node.node_id == validation.root_id)
    tenant_id, allowed_roles = _manual_access()
    with database() as uri, psycopg.connect(raw_psycopg_uri(uri)) as connection:
        postgres_tree = index_tree_postgres(
            connection,
            TENANT_SCHEMAS["northstar-health"],
            tenant_id,
            allowed_roles,
            DOCUMENT_ID,
            nodes,
        )
        db = server_info()
    lines = [
        "RAPTOR-style determinista · no es la reproducción UMAP + GMM del paper",
        "clustering=AgglomerativeClustering(metric='cosine', linkage='average')",
        f"document_id={DOCUMENT_ID} root_id={validation.root_id}",
        "nodes_by_level=" + json.dumps(level_counts, sort_keys=True),
        (
            f"leaf_count={validation.leaf_count} node_count={validation.node_count} "
            f"orphan_count={validation.orphan_count}"
        ),
        f"tree_cache_replayed={str(replayed).lower()}",
        f"validated=true source_page_count={len(root.source_pages)}",
        (
            f"postgres={postgres_tree['schema']}.{postgres_tree['table']} "
            f"db={db['server_version']} pgvector={db['pgvector_extversion']}"
        ),
    ]
    capture(
        LESSON_ID,
        capture_dir=args.capture_dir,
        lines=lines,
        duration_seconds=time.perf_counter() - started,
        key_values={
            "leaf_count": validation.leaf_count,
            "node_count": validation.node_count,
            "levels": validation.max_level + 1,
            "orphan_count": validation.orphan_count,
            "openai_cost_usd": build_manifest["openai_cost_usd"],
            "postgres_node_count": postgres_tree["node_count"],
        },
        artifacts={
            "tree.jsonl": TREE_PATH,
            "summary-manifest.json": build_manifest,
            "postgres-tree.json": postgres_tree,
            "database.json": db,
        },
        provider="openai",
        model_id=str(build_manifest["model_id"]),
        run_extra={
            "raptor_variant": "deterministic-agglomerative",
            "lesson_cap_usd": 0.08,
            "database": db,
            "retrieval_backend": "postgresql-pgvector-raptor-nodes",
        },
        command_args=("--provider", args.provider) if args.provider else (),
    )


if __name__ == "__main__":
    main()
