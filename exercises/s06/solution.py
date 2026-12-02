"""Solo un span enviado puede respaldar una cita."""

from __future__ import annotations

from collections.abc import Callable

from rag_course.generation.answer import AnswerResult, abstain
from rag_course.generation.citations import CitationReport, Claim, validate_citations
from rag_course.generation.context import ContextPackage


def citation_is_valid(cited_chunk_id: str, included_chunk_ids: set[str]) -> bool:
    return cited_chunk_id in included_chunk_ids


def answer_or_abstain(
    evidence: list[str], generator: Callable[[list[str]], str]
) -> tuple[str, str]:
    if not evidence:
        return "not_in_documents", "The available documents do not support an answer."
    return "answered", generator(evidence)


def check_claims(claims: list[Claim], context: ContextPackage) -> CitationReport:
    return validate_citations(claims, context)


def no_evidence_result() -> AnswerResult:
    return abstain("not_in_documents")
