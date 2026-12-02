"""Construcción determinista de contexto bajo un presupuesto explícito."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class Passage:
    chunk_id: str
    document_id: str
    revision: str | int
    page_start: int
    page_end: int
    text: str
    score: float = 0.0
    span_id: str | None = None

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> Passage:
        metadata = value.get("metadata", value)
        return cls(
            chunk_id=str(metadata["chunk_id"]),
            document_id=str(metadata["document_id"]),
            revision=metadata.get("revision", 1),
            page_start=int(metadata.get("page_start", 1)),
            page_end=int(metadata.get("page_end", metadata.get("page_start", 1))),
            text=str(value.get("page_content", value.get("text", ""))),
            score=float(value.get("score", metadata.get("score", 0.0)) or 0.0),
            span_id=str(metadata.get("span_id") or metadata["chunk_id"]),
        )


@dataclass(frozen=True)
class ContextEntry:
    ref: str
    passage: Passage
    token_count: int

    @property
    def span_id(self) -> str:
        return self.passage.span_id or self.passage.chunk_id


@dataclass(frozen=True)
class DiscardedPassage:
    chunk_id: str
    reason: str


@dataclass(frozen=True)
class ContextPackage:
    entries: tuple[ContextEntry, ...]
    discarded: tuple[DiscardedPassage, ...]
    token_budget: int
    tokens_used: int

    @property
    def included_chunk_ids(self) -> tuple[str, ...]:
        return tuple(entry.passage.chunk_id for entry in self.entries)

    def prompt_text(self) -> str:
        blocks = []
        for entry in self.entries:
            passage = entry.passage
            blocks.append(
                f"[{entry.ref}] document={passage.document_id} revision={passage.revision} "
                f"pages={passage.page_start}-{passage.page_end} span={entry.span_id}\n"
                f"{passage.text}"
            )
        return "\n\n".join(blocks)

    def as_dict(self) -> dict[str, Any]:
        return {
            "token_budget": self.token_budget,
            "tokens_used": self.tokens_used,
            "included": [
                {
                    "ref": entry.ref,
                    "span_id": entry.span_id,
                    "token_count": entry.token_count,
                    **asdict(entry.passage),
                }
                for entry in self.entries
            ],
            "discarded": [asdict(item) for item in self.discarded],
        }


def estimate_tokens(text: str) -> int:
    """Estimación conservadora y reproducible; no pretende imitar un tokenizer."""
    return max(1, math.ceil(len(text.encode("utf-8")) / 4))


def _content_key(passage: Passage) -> str:
    normalised = " ".join(passage.text.split()).casefold().encode("utf-8")
    return hashlib.sha256(normalised).hexdigest()


def build_context(passages: Sequence[Passage], *, token_budget: int) -> ContextPackage:
    if token_budget <= 0:
        raise ValueError("El presupuesto debe ser positivo.")
    entries: list[ContextEntry] = []
    discarded: list[DiscardedPassage] = []
    seen: set[str] = set()
    tokens_used = 0
    for passage in passages:
        key = _content_key(passage)
        if key in seen:
            discarded.append(DiscardedPassage(passage.chunk_id, "duplicate_content"))
            continue
        seen.add(key)
        ref = f"S{len(entries) + 1}"
        header = (
            f"[{ref}] document={passage.document_id} revision={passage.revision} "
            f"pages={passage.page_start}-{passage.page_end} "
            f"span={passage.span_id or passage.chunk_id}\n"
        )
        cost = estimate_tokens(header + passage.text)
        if tokens_used + cost > token_budget:
            discarded.append(DiscardedPassage(passage.chunk_id, "context_budget"))
            continue
        entries.append(ContextEntry(ref, passage, cost))
        tokens_used += cost
    return ContextPackage(tuple(entries), tuple(discarded), token_budget, tokens_used)
