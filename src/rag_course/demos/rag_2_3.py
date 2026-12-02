"""Lección 2.3 · chunks estables con texto citable y contexto para embedding."""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Sequence

from rag_course.capture import write_capture_package
from rag_course.cli import demo_parser
from rag_course.demos._group1 import frozen_demo_command, stable_chunk_comparison
from rag_course.heavy import guarded_heavy
from rag_course.ingestion.chunk import ChunkRecord, build_chunks_from_cache

LESSON_ID = "rag-2-3"


def select_samples(chunks: Sequence[ChunkRecord]) -> list[ChunkRecord]:
    counts = Counter(str(chunk.metadata["document_id"]) for chunk in chunks)
    if not counts:
        raise ValueError("No hay chunks cacheados.")
    long_document_id = sorted(counts, key=lambda item: (-counts[item], item))[0]
    manual = [chunk for chunk in chunks if chunk.metadata["document_id"] == long_document_id]
    tables = [chunk for chunk in chunks if chunk.metadata["kind"] == "table"]
    if len(manual) < 2 or not tables:
        raise ValueError("Faltan dos chunks del manual largo o un chunk de tabla.")
    return [manual[0], manual[-1], tables[0]]


def build_evidence(*, validate_corpus_size: bool = False) -> dict:
    first_records = build_chunks_from_cache()
    second_records = build_chunks_from_cache()
    first = [record.model_dump() for record in first_records]
    second = [record.model_dump() for record in second_records]
    comparison = stable_chunk_comparison(first, second)
    if not comparison["same_ids"] or not comparison["same_page_content"]:
        raise ValueError("HybridChunker no produjo chunks estables.")
    if validate_corpus_size and not 700 <= comparison["first_count"] <= 1200:
        raise ValueError(
            f"El corpus debe producir entre 700 y 1200 chunks; produjo {comparison['first_count']}."
        )
    samples = [record.model_dump() for record in select_samples(first_records)]
    return {
        "comparison": comparison,
        "manual_chunks": samples[:2],
        "table_chunk": samples[2],
        "tokenizer": "tiktoken:cl100k_base",
        "max_tokens": 450,
    }


def render(evidence: dict) -> str:
    first, second = evidence["manual_chunks"]
    table = evidence["table_chunk"]
    return (
        "RAG 2.3 | HybridChunker con contrato empresarial\n"
        f"chunks: {evidence['comparison']['first_count']} | "
        f"IDs estables: {str(evidence['comparison']['same_ids']).lower()}\n"
        f"manual A: {first['chunk_id']} | páginas "
        f"{first['metadata']['page_start']}-{first['metadata']['page_end']}\n"
        f"manual B: {second['chunk_id']} | páginas "
        f"{second['metadata']['page_start']}-{second['metadata']['page_end']}\n"
        f"tabla: {table['chunk_id']} | página {table['metadata']['page_start']}\n"
        f"page_content citable != embed_text contextual: "
        f"{str(table['page_content'] != table['embed_text']).lower()}\n"
    )


@guarded_heavy(LESSON_ID)
def main() -> None:
    parser = demo_parser(LESSON_ID)
    args = parser.parse_args()
    started = time.perf_counter()
    evidence = build_evidence(validate_corpus_size=True)
    stdout = render(evidence)
    table = evidence["table_chunk"]
    write_capture_package(
        LESSON_ID,
        command=frozen_demo_command(LESSON_ID, args.capture_dir),
        stdout=stdout,
        stdout_ansi=f"\x1b[1;36m{stdout.splitlines()[0]}\x1b[0m\n"
        + "\n".join(stdout.splitlines()[1:])
        + "\n",
        provider="none",
        duration_seconds=time.perf_counter() - started,
        key_values={
            "chunk_count": evidence["comparison"]["first_count"],
            "stable_rerun": evidence["comparison"]["same_ids"],
            "manual_chunk_a": evidence["manual_chunks"][0]["chunk_id"],
            "manual_chunk_b": evidence["manual_chunks"][1]["chunk_id"],
            "table_chunk": table["chunk_id"],
        },
        artifacts={"chunk-stability.json": evidence},
        capture_dir=args.capture_dir,
        run_extra={
            "chunker": "Docling HybridChunker",
            "tokenizer": evidence["tokenizer"],
            "max_tokens": evidence["max_tokens"],
            "network_calls": 0,
        },
    )
    print(stdout, end="")


if __name__ == "__main__":
    main()
