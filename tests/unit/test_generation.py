from __future__ import annotations

from rag_course.generation.answer import abstain
from rag_course.generation.citations import Citation, Claim, validate_citations
from rag_course.generation.context import Passage, build_context


def _passage(number: int, text: str = "policy evidence") -> Passage:
    return Passage(
        chunk_id=f"chunk-{number}",
        document_id="NSH-HR-101",
        revision=1,
        page_start=number,
        page_end=number,
        text=text,
        span_id=f"span-{number}",
    )


def test_context_budget_deduplicates_and_discards_whole_passages() -> None:
    first = _passage(1, "A" * 40)
    duplicate = _passage(2, "A" * 40)
    second = _passage(3, "B" * 200)
    one = build_context([first], token_budget=1_000)
    context = build_context([first, duplicate, second], token_budget=one.tokens_used)
    assert context.included_chunk_ids == ("chunk-1",)
    assert context.tokens_used <= context.token_budget
    assert {item.reason for item in context.discarded} == {
        "duplicate_content",
        "context_budget",
    }


def test_citation_valid_only_for_span_sent_to_model() -> None:
    context = build_context([_passage(1)], token_budget=1_000)
    valid = Claim("claim", (Citation("S1", "NSH-HR-101", 1, 1, "span-1"),))
    assert validate_citations([valid], context).valid

    forged = Claim("claim", (Citation("S1", "NSH-HR-101", 1, 1, "discarded"),))
    report = validate_citations([forged], context)
    assert not report.valid
    assert report.citation_validity == 0.0


def test_citation_to_discarded_reference_is_rejected() -> None:
    context = build_context([_passage(1)], token_budget=1_000)
    citation = Citation("S2", "NSH-HR-101", 1, 2, "span-2")
    assert not validate_citations([Claim("unsupported", (citation,))], context).valid


def test_abstention_never_calls_generator_or_reveals_document_id() -> None:
    result = abstain("not_authorized")
    assert not result.generator_called
    assert "NSH-COMP-900" not in result.answer
