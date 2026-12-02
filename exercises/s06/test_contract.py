from exercises.s06.solution import answer_or_abstain, citation_is_valid


def test_citation_to_discarded_passage_fails() -> None:
    assert citation_is_valid("kept", {"kept"})
    assert not citation_is_valid("discarded", {"kept"})


def test_not_in_documents_does_not_call_generator() -> None:
    calls = 0

    def generator(_: list[str]) -> str:
        nonlocal calls
        calls += 1
        return "must not run"

    status, _ = answer_or_abstain([], generator)
    assert status == "not_in_documents"
    assert calls == 0


def test_answer_uses_generator_once_when_evidence_exists() -> None:
    calls = 0

    def generator(evidence: list[str]) -> str:
        nonlocal calls
        calls += 1
        return evidence[0]

    status, answer = answer_or_abstain(["supported"], generator)
    assert (status, answer, calls) == ("answered", "supported", 1)
