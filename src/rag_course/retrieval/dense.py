"""Dense retrieval exacto mediante el contrato actual de PGVectorStore."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from langchain_core.documents import Document

from .models import RetrievalCandidate


class DenseStore(Protocol):
    def similarity_search_with_score(
        self,
        query: str,
        k: int | None = None,
        filter: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[tuple[Document, float]]: ...


def dense_search(
    store: DenseStore,
    query: str,
    *,
    k: int = 10,
    authorization_filter: Mapping[str, Any],
) -> list[RetrievalCandidate]:
    """Busca con el filtro autorizado ya resuelto desde identidad confiable."""
    if not query.strip():
        return []
    if k <= 0:
        raise ValueError("k debe ser positivo.")
    if not authorization_filter:
        raise ValueError("Dense retrieval exige un filtro de autorización.")
    pairs = store.similarity_search_with_score(
        query,
        k=k,
        filter=dict(authorization_filter),
    )
    return [
        RetrievalCandidate.from_document(document, dense_score=float(score))
        for document, score in pairs
    ]
