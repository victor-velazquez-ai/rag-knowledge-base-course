"""Valida el corpus v3 escrito a mano antes de generar PDF o embeddings."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rag_course.manifests import write_json

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE_DIR = ROOT / "data" / "sources-v3"
DEFAULT_REPORT = ROOT / "artifacts" / "benchmarks" / "corpus-lint-v3.json"
NOTICE = "FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE"
BANNED_TERMS = (
    "RAG",
    "retrieval",
    "chunk",
    "embedding",
    "prompt",
    "LLM",
    "AI",
    "tenant",
    "evaluation",
    "this course",
)
GENERIC_HEADING_PATTERNS = (
    re.compile(r"^(?:untitled|placeholder|generic heading|content|body|details|topic)$", re.I),
    re.compile(r"^(?:section|page|chapter)\s*(?:\d+|[a-z])?$", re.I),
    re.compile(r"^[A-Z0-9-]+-P\d{2}-B$", re.I),
)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])(?:[\"')\]]*)\s+(?=[A-Z0-9\"'(])")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
FRONTMATTER = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.DOTALL)


@dataclass(frozen=True)
class SourceChunk:
    chunk_id: str
    document_id: str
    heading: str
    text: str
    revision_history: bool


@dataclass(frozen=True)
class SourceDocument:
    path: Path
    document_id: str
    body: str
    notice_count: int
    headings: tuple[str, ...]
    sections: dict[str, str]
    chunks: tuple[SourceChunk, ...]


def _frontmatter(text: str, path: Path) -> tuple[dict[str, str], str]:
    normalized = text.replace("\r\n", "\n")
    match = FRONTMATTER.match(normalized)
    if not match:
        raise ValueError(f"Frontmatter ausente: {path}")
    metadata: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" not in line:
            raise ValueError(f"Frontmatter inválido en {path}: {line!r}")
        key, value = line.split(":", 1)
        metadata[key.strip()] = value.strip()
    return metadata, match.group(2)


def _is_revision_history(heading: str) -> bool:
    lowered = heading.casefold()
    return any(label in lowered for label in ("revision history", "version history", "change log"))


def _parse_source(path: Path) -> SourceDocument:
    metadata, body = _frontmatter(path.read_text(encoding="utf-8"), path)
    document_id = metadata.get("document_id", path.stem)
    headings: list[str] = []
    sections: dict[str, list[str]] = defaultdict(list)
    chunks: list[SourceChunk] = []
    current_heading = "Document notice"
    current_lines: list[str] = []
    ordinal = 0

    def flush() -> None:
        nonlocal ordinal
        text = "\n".join(current_lines).strip()
        if text:
            chunks.append(
                SourceChunk(
                    chunk_id=f"{document_id}:source:{ordinal:04d}",
                    document_id=document_id,
                    heading=current_heading,
                    text=text,
                    revision_history=_is_revision_history(current_heading),
                )
            )
            sections[current_heading].append(text)
            ordinal += 1

    for raw_line in body.splitlines():
        line = raw_line.rstrip()
        if line.strip() == "[[PAGE]]":
            flush()
            current_lines = []
            continue
        match = HEADING.match(line.strip())
        if match:
            flush()
            current_lines = []
            current_heading = match.group(2).strip()
            headings.append(current_heading)
            continue
        current_lines.append(line)
    flush()
    return SourceDocument(
        path=path,
        document_id=document_id,
        body=body,
        notice_count=sum(line.strip() == NOTICE for line in body.splitlines()),
        headings=tuple(headings),
        sections={key: "\n".join(values) for key, values in sections.items()},
        chunks=tuple(chunks),
    )


def _plain_text(text: str) -> str:
    lines: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line == NOTICE:
            continue
        if line.startswith("|") and line.endswith("|"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if cells and all(set(cell) <= {"-", ":", " "} for cell in cells):
                continue
            line = ". ".join(cell for cell in cells if cell)
        line = re.sub(r"^(?:[-*+]\s+|\d+[.)]\s+)", "", line)
        line = re.sub(r"[*_`]+", "", line)
        lines.append(line)
    return " ".join(lines)


def _sentences(chunk: SourceChunk) -> list[tuple[str, str]]:
    if chunk.revision_history:
        return []
    plain = _plain_text(chunk.text)
    records: list[tuple[str, str]] = []
    for value in SENTENCE_SPLIT.split(plain):
        sentence = " ".join(value.strip().split()).strip(" -")
        if len(sentence) <= 40 or sentence == NOTICE:
            continue
        records.append((sentence.casefold(), sentence))
    return records


def _load_runtime_chunks(path: Path) -> list[SourceChunk]:
    chunks: list[SourceChunk] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        record = json.loads(line)
        metadata = record.get("metadata", {})
        heading_value = metadata.get("section_path", [])
        heading = " > ".join(str(item) for item in heading_value) or "Unheaded"
        chunks.append(
            SourceChunk(
                chunk_id=str(record.get("chunk_id") or f"runtime:{line_number}"),
                document_id=str(metadata.get("document_id", "unknown")),
                heading=heading,
                text=str(record.get("page_content", "")),
                revision_history=_is_revision_history(heading),
            )
        )
    return chunks


def _repetition_report(chunks: Iterable[SourceChunk]) -> dict[str, Any]:
    chunk_list = list(chunks)
    corpus_members: dict[str, set[str]] = defaultdict(set)
    document_members: dict[tuple[str, str], set[str]] = defaultdict(set)
    display: dict[str, str] = {}
    for chunk in chunk_list:
        for normalized, sentence in set(_sentences(chunk)):
            display.setdefault(normalized, sentence)
            corpus_members[normalized].add(chunk.chunk_id)
            document_members[(chunk.document_id, normalized)].add(chunk.chunk_id)

    repeated = {sentence for sentence, members in corpus_members.items() if len(members) > 1}
    repeated_chunk_ids = {
        chunk_id for sentence in repeated for chunk_id in corpus_members[sentence]
    }
    corpus_violations = [
        {
            "sentence": display[sentence],
            "chunk_count": len(members),
            "chunk_ids": sorted(members),
        }
        for sentence, members in corpus_members.items()
        if len(members) > 3
    ]
    document_violations = [
        {
            "document_id": document_id,
            "sentence": display[sentence],
            "chunk_count": len(members),
            "chunk_ids": sorted(members),
        }
        for (document_id, sentence), members in document_members.items()
        if len(members) > 3
    ]
    share = len(repeated_chunk_ids) / len(chunk_list) if chunk_list else 0.0
    return {
        "chunk_count": len(chunk_list),
        "long_sentence_count": len(corpus_members),
        "repeated_sentence_count": len(repeated),
        "chunks_with_any_repeated_sentence": len(repeated_chunk_ids),
        "repeated_chunk_share": round(share, 8),
        "target_share_lt_0_05": share < 0.05,
        "max_corpus_chunk_count": max(map(len, corpus_members.values()), default=0),
        "corpus_violations": sorted(
            corpus_violations, key=lambda item: (-item["chunk_count"], item["sentence"])
        ),
        "document_violations": sorted(
            document_violations,
            key=lambda item: (item["document_id"], -item["chunk_count"], item["sentence"]),
        ),
    }


def _facts_report(document: SourceDocument, facts_path: Path) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    facts = json.loads(facts_path.read_text(encoding="utf-8"))
    if not isinstance(facts, list):
        raise ValueError(f"Facts no es una lista: {facts_path}")
    for fact in facts:
        fact_id = str(fact.get("fact_id", "unknown"))
        section = str(fact.get("section", ""))
        value = fact.get("value")
        values = value if isinstance(value, list) else [value]
        section_text = document.sections.get(section)
        if section_text is None:
            failures.append(
                {
                    "fact_id": fact_id,
                    "section": section,
                    "value": str(value),
                    "error": "section_missing",
                }
            )
            continue
        for item in values:
            expected = str(item)
            if expected not in section_text:
                failures.append(
                    {
                        "fact_id": fact_id,
                        "section": section,
                        "value": expected,
                        "error": "value_not_verbatim_in_section",
                    }
                )
    return {"fact_count": len(facts), "failures": failures}


def lint(source_dir: Path, chunks_path: Path | None = None) -> dict[str, Any]:
    source_paths = sorted(source_dir.glob("*.md"))
    source_paths = [path for path in source_paths if not path.name.startswith("WRITER-")]
    documents = [_parse_source(path) for path in source_paths]
    facts_paths = sorted(source_dir.glob("*.facts.json"))
    facts_by_stem = {path.name.removesuffix(".facts.json"): path for path in facts_paths}
    sources_by_stem = {document.path.stem: document for document in documents}

    facts_failures: list[dict[str, str]] = []
    fact_count = 0
    for stem, document in sources_by_stem.items():
        facts_path = facts_by_stem.get(stem)
        if facts_path is None:
            facts_failures.append(
                {"document_id": document.document_id, "error": "facts_file_missing"}
            )
            continue
        result = _facts_report(document, facts_path)
        fact_count += result["fact_count"]
        facts_failures.extend(
            {"document_id": document.document_id, **failure} for failure in result["failures"]
        )
    for stem in sorted(set(facts_by_stem) - set(sources_by_stem)):
        facts_failures.append({"document_id": stem, "error": "source_file_missing"})

    banned: list[dict[str, Any]] = []
    for document in documents:
        _, body = _frontmatter(document.path.read_text(encoding="utf-8"), document.path)
        for term in BANNED_TERMS:
            matches = list(
                re.finditer(rf"(?i)(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", body)
            )
            if matches:
                banned.append(
                    {
                        "document_id": document.document_id,
                        "term": term,
                        "occurrences": len(matches),
                    }
                )

    generic_headings = [
        {"document_id": document.document_id, "heading": heading}
        for document in documents
        for heading in document.headings
        if any(pattern.fullmatch(heading) for pattern in GENERIC_HEADING_PATTERNS)
    ]
    source_repetition = _repetition_report(
        chunk for document in documents for chunk in document.chunks
    )
    repetition = (
        _repetition_report(_load_runtime_chunks(chunks_path))
        if chunks_path is not None
        else source_repetition
    )
    notice_failures = [
        {"document_id": document.document_id, "notice_count": document.notice_count}
        for document in documents
        if document.notice_count != 1
    ]
    counts_ok = len(documents) == 44 and len(facts_paths) == 44
    passed = all(
        (
            counts_ok,
            not facts_failures,
            not banned,
            not generic_headings,
            not notice_failures,
            not repetition["corpus_violations"],
            not repetition["document_violations"],
            repetition["target_share_lt_0_05"],
            not source_repetition["corpus_violations"],
            not source_repetition["document_violations"],
            source_repetition["target_share_lt_0_05"],
        )
    )
    return {
        "schema_version": 1,
        "corpus_version": "v3",
        "passed": passed,
        "source_dir": source_dir.relative_to(ROOT).as_posix(),
        "repetition_basis": "hybrid_chunks" if chunks_path else "markdown_sections",
        "document_count": len(documents),
        "facts_file_count": len(facts_paths),
        "fact_count": fact_count,
        "counts_ok": counts_ok,
        "repetition": repetition,
        "source_repetition": source_repetition,
        "facts_failures": facts_failures,
        "banned_meta_words": banned,
        "generic_headings": generic_headings,
        "notice_failures": notice_failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE_DIR)
    parser.add_argument("--chunks", type=Path)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    report = lint(args.source_dir.resolve(), args.chunks.resolve() if args.chunks else None)
    write_json(args.report, report)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
