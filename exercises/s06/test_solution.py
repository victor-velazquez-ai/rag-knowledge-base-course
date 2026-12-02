from rag_course.generation.citations import Citation, Claim
from rag_course.generation.context import Passage, build_context

from .solution import check_claims, no_evidence_result


def test_cita_incluida_pasa_y_descartada_falla() -> None:
    context = build_context(
        [Passage("kept", "DOC", 1, 2, 2, "supported fact", span_id="kept")],
        token_budget=50,
    )
    valid = Claim("fact", (Citation("S1", "DOC", 1, 2, "kept"),))
    invalid = Claim("other", (Citation("S2", "DOC", 1, 2, "dropped"),))

    assert check_claims([valid], context).valid is True
    assert check_claims([invalid], context).valid is False


def test_fuera_de_documentos_no_llama_generador() -> None:
    result = no_evidence_result()
    assert result.status == "not_in_documents"
    assert result.generator_called is False
