"""Contratos pequeños compartidos por las lecciones de retrieval."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from langchain_core.documents import Document


@dataclass(frozen=True)
class RetrievalCandidate:
    """Pasaje recuperado con provenance y trazas de ranking."""

    chunk_id: str
    document_id: str
    tenant_id: str
    text: str
    embed_text: str
    page_start: int
    page_end: int
    allowed_roles: tuple[str, ...] = ()
    dense_score: float | None = None
    lexical_score: float | None = None
    rerank_score: float | None = None
    ranks: dict[str, int] = field(default_factory=dict)
    rrf_score: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_document(
        cls,
        document: Document,
        *,
        dense_score: float | None = None,
        lexical_score: float | None = None,
    ) -> RetrievalCandidate:
        metadata = dict(document.metadata)
        chunk_id = str(document.id or metadata.get("chunk_id") or metadata.get("id") or "")
        if not chunk_id:
            raise ValueError("El candidato no tiene chunk_id.")
        page_start = int(metadata.get("page_start", metadata.get("page", 0)))
        page_end = int(metadata.get("page_end", page_start))
        roles = tuple(str(role) for role in metadata.get("allowed_roles", ()))
        return cls(
            chunk_id=chunk_id,
            document_id=str(metadata.get("document_id", "")),
            tenant_id=str(metadata.get("tenant_id", "")),
            text=document.page_content,
            embed_text=str(metadata.get("embed_text", document.page_content)),
            page_start=page_start,
            page_end=page_end,
            allowed_roles=roles,
            dense_score=dense_score,
            lexical_score=lexical_score,
            metadata=metadata,
        )

    def with_trace(self, **changes: Any) -> RetrievalCandidate:
        return replace(self, **changes)

    def to_document(self) -> Document:
        metadata = {
            **self.metadata,
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "tenant_id": self.tenant_id,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "allowed_roles": list(self.allowed_roles),
            "embed_text": self.embed_text,
        }
        return Document(id=self.chunk_id, page_content=self.text, metadata=metadata)


def candidate_ids(candidates: list[RetrievalCandidate]) -> list[str]:
    return [candidate.chunk_id for candidate in candidates]
