"""Estados de respuesta, generación grounded y abstención sin llamada."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict

from .citations import Citation, CitationReport, Claim, validate_citations
from .context import ContextPackage

AnswerStatus = Literal[
    "answered",
    "not_in_documents",
    "not_authorized",
    "conflict",
    "retrieval_error",
]


class Invokable(Protocol):
    def invoke(self, messages: Any, **kwargs: Any) -> Any: ...


class CitationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ref: str
    document_id: str
    revision: str | int
    page: int
    span_id: str


class ClaimPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str
    citations: list[CitationPayload]


class AnswerPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["answered", "conflict"]
    answer: str
    claims: list[ClaimPayload]


@dataclass(frozen=True)
class AnswerResult:
    status: AnswerStatus
    answer: str
    claims: tuple[Claim, ...]
    citation_report: CitationReport
    generator_called: bool
    model_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "answer": self.answer,
            "claims": [asdict(claim) for claim in self.claims],
            "citation_report": self.citation_report.as_dict(),
            "generator_called": self.generator_called,
            "model_id": self.model_id,
        }


PUBLIC_ABSTENTIONS: dict[AnswerStatus, str] = {
    "not_in_documents": "No está respaldado por los documentos disponibles.",
    "not_authorized": "No hay evidencia autorizada disponible para responder.",
    "retrieval_error": "No fue posible consultar la base de conocimiento.",
    "conflict": "Los documentos autorizados contienen revisiones en conflicto.",
    "answered": "",
}


def abstain(status: AnswerStatus) -> AnswerResult:
    if status == "answered":
        raise ValueError("answered requiere generación y evidencia.")
    empty = CitationReport(True, 1.0, 1.0, ())
    return AnswerResult(status, PUBLIC_ABSTENTIONS[status], (), empty, False)


def _content_text(message: Any) -> str:
    content = getattr(message, "content", message)
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return json.dumps(content, ensure_ascii=False)
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and "text" in block:
                parts.append(str(block["text"]))
        return "\n".join(parts)
    return str(content)


def _parse_payload(message: Any) -> AnswerPayload:
    text = _content_text(message).strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    if not text.startswith("{"):
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            text = text[start : end + 1]
    return AnswerPayload.model_validate_json(text)


def _claims(payload: AnswerPayload) -> tuple[Claim, ...]:
    return tuple(
        Claim(
            item.text,
            tuple(Citation(**citation.model_dump()) for citation in item.citations),
        )
        for item in payload.claims
    )


def generation_messages(
    question: str, context: ContextPackage, *, expected_status: Literal["answered", "conflict"]
) -> list[dict[str, str]]:
    contract = {
        "status": expected_status,
        "answer": "string",
        "claims": [
            {
                "text": "claim verificable",
                "citations": [
                    {
                        "ref": "S1",
                        "document_id": "exacto",
                        "revision": "exacta",
                        "page": 1,
                        "span_id": "exacto",
                    }
                ],
            }
        ],
    }
    conflict_rule = (
        " Si hay conflicto, cita al menos un span de cada revisión contradictoria."
        if expected_status == "conflict"
        else ""
    )
    system = (
        "Responde solo con el contexto autorizado. Cada claim verificable debe citar uno o más "
        "spans usando exactamente sus metadatos. Devuelve exclusivamente JSON válido con este "
        f"contrato: {json.dumps(contract, ensure_ascii=False)}. "
        "Copia revision exactamente como string; una revisión con punto, por ejemplo 2026.1, "
        "debe llevar comillas JSON. "
        f"El status debe ser {expected_status}. No inventes identificadores.{conflict_rule}"
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"Contexto:\n{context.prompt_text()}\n\nPregunta: {question}"},
    ]


def generate_grounded_answer(
    question: str,
    context: ContextPackage,
    model: Invokable,
    *,
    expected_status: Literal["answered", "conflict"] = "answered",
) -> AnswerResult:
    if not context.entries:
        return abstain("not_in_documents")
    message = model.invoke(generation_messages(question, context, expected_status=expected_status))
    payload = _parse_payload(message)
    if payload.status != expected_status:
        raise ValueError(
            f"El modelo devolvió status={payload.status}; se esperaba {expected_status}."
        )
    claims = _claims(payload)
    report = validate_citations(claims, context)
    if not report.valid:
        raise ValueError("Citas inválidas: " + "; ".join(report.errors))
    if expected_status == "conflict":
        cited_revisions = {citation.revision for claim in claims for citation in claim.citations}
        context_revisions = {entry.passage.revision for entry in context.entries}
        if len(context_revisions) > 1 and not context_revisions <= cited_revisions:
            raise ValueError("El conflicto no citó todas las revisiones autorizadas.")
    metadata = getattr(message, "response_metadata", {}) or {}
    model_id = str(metadata.get("model_name")) if metadata.get("model_name") else None
    return AnswerResult(payload.status, payload.answer, claims, report, True, model_id)
