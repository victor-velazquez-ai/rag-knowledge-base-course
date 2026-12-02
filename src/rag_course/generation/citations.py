"""Validación de citas contra los spans realmente enviados al generador."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Any

from .context import ContextPackage


@dataclass(frozen=True)
class Citation:
    ref: str
    document_id: str
    revision: str | int
    page: int
    span_id: str


@dataclass(frozen=True)
class Claim:
    text: str
    citations: tuple[Citation, ...]
    verifiable: bool = True


@dataclass(frozen=True)
class CitationReport:
    valid: bool
    citation_validity: float
    citation_coverage: float
    errors: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_citations(claims: Sequence[Claim], context: ContextPackage) -> CitationReport:
    by_ref = {entry.ref: entry for entry in context.entries}
    errors: list[str] = []
    total = 0
    valid = 0
    covered = 0
    verifiable = 0
    for claim_index, claim in enumerate(claims, 1):
        claim_has_valid = False
        if claim.verifiable:
            verifiable += 1
        for citation in claim.citations:
            total += 1
            entry = by_ref.get(citation.ref)
            if entry is None:
                errors.append(f"claim {claim_index}: ref {citation.ref} no estuvo en contexto")
                continue
            passage = entry.passage
            matches = (
                citation.document_id == passage.document_id
                and citation.revision == passage.revision
                and passage.page_start <= citation.page <= passage.page_end
                and citation.span_id == entry.span_id
            )
            if not matches:
                errors.append(f"claim {claim_index}: metadatos no coinciden para {citation.ref}")
                continue
            valid += 1
            claim_has_valid = True
        if claim.verifiable and claim_has_valid:
            covered += 1
        elif claim.verifiable and not claim.citations:
            errors.append(f"claim {claim_index}: claim verificable sin cita")
    return CitationReport(
        valid=not errors,
        citation_validity=valid / total if total else float(not verifiable),
        citation_coverage=covered / verifiable if verifiable else 1.0,
        errors=tuple(errors),
    )
