"""HybridChunker: texto contextualizado para embedding y pasaje citable separado."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import tiktoken
from docling_core.transforms.chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.openai import OpenAITokenizer
from docling_core.types.doc import DoclingDocument
from pydantic import BaseModel, ConfigDict

from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT
from rag_course.manifests import hash_records, sha256_file, sha256_text, write_json

ADJACENT_MERGE_MAX_TOKENS = 250


class ChunkRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    page_content: str
    embed_text: str
    metadata: dict[str, Any]


def hybrid_chunker() -> HybridChunker:
    tokenizer = OpenAITokenizer(
        tokenizer=tiktoken.get_encoding("cl100k_base"),
        max_tokens=450,
    )
    return HybridChunker(
        tokenizer=tokenizer,
        repeat_table_header=True,
        merge_peers=True,
        always_emit_headings=True,
    )


def _merge_adjacent_sections(
    records: list[ChunkRecord], document_meta: dict[str, Any]
) -> list[ChunkRecord]:
    """Une como máximo dos secciones vecinas de una página sin tocar tablas."""
    encoding = tiktoken.get_encoding("cl100k_base")
    groups: list[list[ChunkRecord]] = []
    index = 0
    while index < len(records):
        first = records[index]
        group = [first]
        if index + 1 < len(records):
            second = records[index + 1]
            first_page = first.metadata["page_start"]
            same_single_page = (
                first_page is not None
                and first_page == first.metadata["page_end"]
                and first_page == second.metadata["page_start"]
                and first_page == second.metadata["page_end"]
            )
            combined_embed = f"{first.embed_text}\n\n{second.embed_text}"
            if (
                first.metadata["kind"] == "text"
                and second.metadata["kind"] == "text"
                and same_single_page
                and len(encoding.encode(combined_embed)) <= ADJACENT_MERGE_MAX_TOKENS
            ):
                group.append(second)
                index += 1
        groups.append(group)
        index += 1

    merged: list[ChunkRecord] = []
    for ordinal, group in enumerate(groups):
        page_content = "\n\n".join(item.page_content for item in group)
        embed_text = "\n\n".join(item.embed_text for item in group)
        content_sha256 = sha256_text(page_content)
        chunk_id = (
            f"{document_meta['tenant_id']}:{document_meta['document_id']}:"
            f"{document_meta['revision']}:{content_sha256[:12]}:{ordinal:04d}"
        )
        metadata = dict(group[0].metadata)
        section_path = []
        source_refs = []
        for item in group:
            for heading in item.metadata["section_path"]:
                if heading not in section_path:
                    section_path.append(heading)
            for source_ref in item.metadata["source_refs"]:
                if source_ref not in source_refs:
                    source_refs.append(source_ref)
        metadata.update(
            {
                "chunk_id": chunk_id,
                "content_sha256": content_sha256,
                "section_path": section_path,
                "source_refs": source_refs,
                "merged_section_count": len(group),
            }
        )
        merged.append(
            ChunkRecord(
                chunk_id=chunk_id,
                page_content=page_content,
                embed_text=embed_text,
                metadata=metadata,
            )
        )
    return merged


def _document_records(document_meta: dict[str, Any], docling_root: Path) -> list[ChunkRecord]:
    document_id = document_meta["document_id"]
    document = DoclingDocument.load_from_json(docling_root / f"{document_id}.json")
    chunker = hybrid_chunker()
    records: list[ChunkRecord] = []
    ordinal = 0
    for chunk in chunker.chunk(document):
        page_content = chunk.text.strip()
        normalized = page_content.replace("—", "-")
        if not page_content or normalized == (
            "FICTION - INTERNAL OPERATIONS ONLY - NO PATIENT DATA - NOT MEDICAL ADVICE"
        ):
            continue
        embed_text = chunker.contextualize(chunk).strip()
        content_sha256 = sha256_text(page_content)
        provenance = [prov for item in chunk.meta.doc_items for prov in (item.prov or [])]
        pages = sorted({prov.page_no for prov in provenance})
        labels = {item.label.value for item in chunk.meta.doc_items}
        kind = "table" if "table" in labels else "text"
        chunk_id = (
            f"{document_meta['tenant_id']}:{document_id}:{document_meta['revision']}:"
            f"{content_sha256[:12]}:{ordinal:04d}"
        )
        records.append(
            ChunkRecord(
                chunk_id=chunk_id,
                page_content=page_content,
                embed_text=embed_text,
                metadata={
                    "chunk_id": chunk_id,
                    "tenant_id": document_meta["tenant_id"],
                    "document_id": document_id,
                    "revision": document_meta["revision"],
                    "status": document_meta["status"],
                    "effective_date": document_meta["effective_date"],
                    "department": document_meta["department"],
                    "title": document_meta["title"],
                    "section_path": list(chunk.meta.headings or []),
                    "page_start": min(pages) if pages else None,
                    "page_end": max(pages) if pages else None,
                    "kind": kind,
                    "allowed_roles": document_meta["allowed_roles"],
                    "fictional": True,
                    "content_sha256": content_sha256,
                    "knowledge_version": document_meta["knowledge_version"],
                    "source_refs": [item.self_ref for item in chunk.meta.doc_items],
                },
            )
        )
        ordinal += 1
    return _merge_adjacent_sections(records, document_meta)


def build_chunks_from_cache(
    *,
    output_path: str | Path | None = None,
    docling_root: str | Path | None = None,
) -> list[ChunkRecord]:
    """Reconstruye únicamente desde JSON Docling; no abre PDF, red ni proveedor."""
    corpus = json.loads((DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8"))
    parsed_root = Path(docling_root or ARTIFACTS_ROOT / "docling")
    records = [
        record
        for document_meta in corpus["documents"]
        for record in _document_records(document_meta, parsed_root)
    ]
    if output_path:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = "\n".join(
            json.dumps(record.model_dump(), sort_keys=True, ensure_ascii=False)
            for record in records
        )
        target.write_text(payload + "\n", encoding="utf-8", newline="\n")
    return records


def load_chunks(path: str | Path | None = None) -> list[ChunkRecord]:
    target = Path(path or ARTIFACTS_ROOT / "chunks.jsonl")
    return [
        ChunkRecord.model_validate_json(line)
        for line in target.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_and_prove_stability() -> dict[str, Any]:
    target = ARTIFACTS_ROOT / "chunks.jsonl"
    first = build_chunks_from_cache(output_path=target)
    first_bytes = target.read_bytes()
    second = build_chunks_from_cache()
    second_bytes = (
        "\n".join(
            json.dumps(record.model_dump(), sort_keys=True, ensure_ascii=False) for record in second
        )
        + "\n"
    ).encode("utf-8")
    if first_bytes != second_bytes:
        raise RuntimeError("Los chunks no son estables entre dos reconstrucciones.")
    manifest = {
        "schema_version": 1,
        "chunk_count": len(first),
        "chunks_sha256": sha256_file(target),
        "records_hash": hash_records([record.model_dump() for record in first]),
        "stable_rerun_proven": True,
        "chunk_id_contract": "{tenant}:{document_id}:{revision}:{content_sha12}:{ordinal:04d}",
        "tokenizer": "tiktoken:cl100k_base",
        "max_tokens": 450,
        "adjacent_section_merge": {
            "enabled": True,
            "maximum_sections": 2,
            "same_page_only": True,
            "tables_merged": False,
            "max_combined_embed_tokens": ADJACENT_MERGE_MAX_TOKENS,
            "reason": "Keep the authored v3 corpus inside the frozen 700-1200 chunk design band.",
        },
        "docling_json": {
            item.stem: sha256_file(item)
            for item in sorted((ARTIFACTS_ROOT / "docling").glob("*.json"))
        },
    }
    write_json(ARTIFACTS_ROOT / "chunks-manifest.json", manifest)
    return manifest
