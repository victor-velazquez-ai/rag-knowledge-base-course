"""Pipeline didáctico que hace visible el orden de los controles de acceso."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .acl import filter_authorized
from .identity import Principal

Candidate = Mapping[str, Any]
Reranker = Callable[[str, Sequence[Candidate]], Sequence[Candidate]]


def _metadata(candidate: Candidate) -> Mapping[str, Any]:
    value = candidate.get("metadata", candidate)
    return value if isinstance(value, Mapping) else {}


def candidate_id(candidate: Candidate) -> str:
    return str(_metadata(candidate).get("chunk_id", candidate.get("chunk_id", "unknown")))


def _text(candidate: Candidate) -> str:
    return str(candidate.get("page_content", candidate.get("text", "")))


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9][a-z0-9_-]+", text.casefold()))


def lexical_shortlist(
    query: str, candidates: Iterable[Candidate], *, limit: int
) -> list[Candidate]:
    """Ranking pequeño y determinista; la lección mide seguridad, no calidad IR."""
    query_tokens = _tokens(query)
    scored = []
    for position, candidate in enumerate(candidates):
        overlap = len(query_tokens.intersection(_tokens(_text(candidate))))
        scored.append((overlap, -position, candidate_id(candidate), candidate))
    scored.sort(key=lambda row: (row[0], row[1], row[2]), reverse=True)
    return [row[3] for row in scored[:limit]]


@dataclass(frozen=True)
class SecurityTrace:
    principal_tenant: str
    principal_roles: tuple[str, ...]
    input_ids: tuple[str, ...]
    authorized_pool_ids: tuple[str, ...]
    discarded: tuple[dict[str, str], ...]
    shortlist_ids: tuple[str, ...]
    reranker_input_ids: tuple[str, ...]
    context_ids: tuple[str, ...]

    def assert_pre_model_isolation(self) -> None:
        forbidden = {item["chunk_id"] for item in self.discarded}
        if forbidden.intersection(self.reranker_input_ids):
            raise AssertionError("Un chunk prohibido llegó al reranker.")
        if forbidden.intersection(self.context_ids):
            raise AssertionError("Un chunk prohibido llegó al contexto.")


def secure_retrieve(
    principal: Principal,
    query: str,
    candidates: Sequence[Candidate],
    *,
    reranker: Reranker | None = None,
    shortlist_k: int = 8,
    context_k: int = 4,
) -> tuple[list[Candidate], SecurityTrace]:
    """Filtra tenant/ACL antes de puntuar, rerankear y construir contexto."""
    authorized, discarded = filter_authorized(principal, candidates)
    shortlist = lexical_shortlist(query, authorized, limit=shortlist_k)
    reranker_input = tuple(candidate_id(item) for item in shortlist)
    reranked = list(reranker(query, shortlist)) if reranker else shortlist
    context = reranked[:context_k]
    trace = SecurityTrace(
        principal_tenant=principal.tenant_id,
        principal_roles=tuple(sorted(principal.roles)),
        input_ids=tuple(candidate_id(item) for item in candidates),
        authorized_pool_ids=tuple(candidate_id(item) for item in authorized),
        discarded=tuple(discarded),
        shortlist_ids=tuple(candidate_id(item) for item in shortlist),
        reranker_input_ids=reranker_input,
        context_ids=tuple(candidate_id(item) for item in context),
    )
    trace.assert_pre_model_isolation()
    return context, trace
