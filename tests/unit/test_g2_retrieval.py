from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from langchain_core.documents import Document

from rag_course.demos._group2_support import CourseChunk
from rag_course.demos.rag_3_3 import _format_vocabulary_probe, _vocabulary_probe
from rag_course.retrieval.cross_encoder_sanity_v3 import select_sanity_pairs
from rag_course.retrieval.models import RetrievalCandidate
from rag_course.retrieval.rerank import (
    apply_listwise,
    benchmark_cross_encoder,
    cross_encoder_rerank,
    cross_encoder_scores,
    listwise_messages,
    parse_listwise,
)
from rag_course.retrieval.rewrite import bounded_queries, parse_rewrites
from rag_course.retrieval.rrf import fuse_candidates, reciprocal_rank_fusion


def candidate(item_id: str, *, dense: float | None = None) -> RetrievalCandidate:
    return RetrievalCandidate(
        chunk_id=item_id,
        document_id=f"doc-{item_id}",
        tenant_id="northstar-health",
        text=f"Passage {item_id}",
        embed_text=f"Policy > Passage {item_id}",
        page_start=1,
        page_end=1,
        dense_score=dense,
    )


def test_candidate_from_document_conserva_texto_y_provenance() -> None:
    document = Document(
        id="chunk-1",
        page_content="Texto citable",
        metadata={
            "document_id": "NSH-IT-220",
            "tenant_id": "northstar-health",
            "page_start": 2,
            "page_end": 3,
            "allowed_roles": ["employee"],
            "embed_text": "Access > Texto citable",
        },
    )
    result = RetrievalCandidate.from_document(document, dense_score=0.91)
    assert result.text == "Texto citable"
    assert result.embed_text.startswith("Access")
    assert result.page_start == 2 and result.page_end == 3
    assert result.allowed_roles == ("employee",)


def test_rrf_usa_rangos_uno_based_y_deduplica_cada_lista() -> None:
    fused = reciprocal_rank_fusion({"dense": ["a", "a", "b"], "lexical": ["b", "c", "a"]}, k=60)
    by_id = {item.item_id: item for item in fused}
    assert by_id["a"].ranks == {"dense": 1, "lexical": 3}
    assert by_id["b"].ranks == {"dense": 2, "lexical": 1}
    assert math.isclose(by_id["a"].score, 1 / 61 + 1 / 63)
    assert math.isclose(by_id["b"].score, 1 / 62 + 1 / 61)
    assert [item.item_id for item in fused][:2] == ["b", "a"]


def test_fusion_conserva_scores_originales_y_acota_shortlist() -> None:
    dense = [candidate("a", dense=0.8), candidate("b", dense=0.7)]
    lexical = [candidate("b"), candidate("c")]
    fused = fuse_candidates({"dense": dense, "lexical": lexical}, limit=2)
    assert [item.chunk_id for item in fused] == ["b", "a"]
    assert fused[1].dense_score == 0.8
    assert fused[0].rrf_score is not None


class FakeEncoder:
    def rerank(self, query: str, documents: list[str]) -> list[float]:
        assert query == "question"
        assert documents == ["Passage a", "Passage b", "Passage c"]
        return [0.1, 0.9, 0.4]


def test_cross_encoder_reordena_el_mismo_pool() -> None:
    initial = [candidate("a"), candidate("b"), candidate("c")]
    result = cross_encoder_rerank("question", initial, encoder=FakeEncoder())
    assert [item.chunk_id for item in result] == ["b", "c", "a"]
    assert {item.chunk_id for item in result} == {item.chunk_id for item in initial}
    assert [item.rerank_score for item in result] == [0.9, 0.4, 0.1]


def test_cross_encoder_sanity_usa_query_con_page_content_y_expone_scores() -> None:
    class PairEncoder:
        def rerank(self, query: str, documents: list[str]) -> list[float]:
            assert query == "How much vacation do I get?"
            assert documents == ["Vacation allowance is 18 days.", "Generator inspection log."]
            return [7.25, -4.5]

    gold = candidate("gold").with_trace(
        text="Vacation allowance is 18 days.",
        embed_text="Employee handbook > PTO > Vacation allowance is 18 days.",
    )
    unrelated = candidate("unrelated").with_trace(
        text="Generator inspection log.",
        embed_text="Facilities > Generator inspection log.",
    )
    assert cross_encoder_scores(
        "How much vacation do I get?",
        [gold, unrelated],
        encoder=PairEncoder(),
    ) == [7.25, -4.5]


def test_vocabulary_probe_formatea_tres_frases_con_fake_determinista() -> None:
    class DeterministicProbeEncoder:
        scores = {
            "Frozen eval wording": (-11.1, -11.4),
            "How many paid time off days do full-time employees receive per year?": (8.5, -11.3),
            "how many PTO days per year": (5.8, -11.2),
        }

        def rerank(self, query: str, documents: list[str]) -> tuple[float, float]:
            assert documents == ["Gold PTO passage", "Unrelated FAC-RED passage"]
            return self.scores[query]

    sanity = {
        "cases": [
            {
                "query_id": "q01",
                "question": "Frozen eval wording",
                "gold_chunk_id": "gold-q01",
                "gold_passage": "Gold PTO passage",
                "unrelated_chunk_id": "unrelated-fac-red",
                "unrelated_document_id": "NSH-FAC-120",
                "unrelated_passage": "Unrelated FAC-RED passage",
            }
        ]
    }

    probe = _vocabulary_probe(DeterministicProbeEncoder(), sanity)

    assert [row["phrasing_label"] for row in probe["phrasings"]] == [
        "frozen_eval",
        "policy_wording_probe",
        "acronym_wording_probe",
    ]
    assert _format_vocabulary_probe(probe) == [
        "sonda de vocabulario (no es parte del eval)",
        "  frozen_eval gold_raw=-11.100000 unrelated_raw=-11.400000 margin=+0.300000",
        "  policy_wording_probe gold_raw=+8.500000 unrelated_raw=-11.300000 margin=+19.800000",
        "  acronym_wording_probe gold_raw=+5.800000 unrelated_raw=-11.200000 margin=+17.000000",
    ]


def test_listwise_exige_exactamente_el_shortlist() -> None:
    content = '{"ordered_chunk_ids":["c","a","b"],"rationale":"best match"}'
    ranking = parse_listwise(content, ["a", "b", "c"])
    result = apply_listwise([candidate("a"), candidate("b"), candidate("c")], ranking)
    assert [item.chunk_id for item in result] == ["c", "a", "b"]
    with pytest.raises(ValueError, match="shortlist"):
        parse_listwise(
            '{"ordered_chunk_ids":["a","invented"],"rationale":""}',
            ["a", "b"],
        )


def test_listwise_acota_texto_pero_no_el_shortlist() -> None:
    items = [candidate("a").with_trace(text="x" * 400, embed_text="heading > " + "y" * 400)]
    messages = listwise_messages("question", items, max_passage_chars=200)
    payload = json.loads(messages[-1]["content"])
    assert payload["passages"][0]["text"] == "x" * 200
    assert payload["passages"][0]["chunk_id"] == "a"


def test_rewrite_original_siempre_participa_y_hay_maximo_tres() -> None:
    parsed = parse_rewrites(
        'texto {"queries":["service account reset","NSH IT recovery"],"rationale":"vocab"}'
    )
    queries = bounded_queries(
        "How do I regain automation credentials?",
        [*parsed.queries, "unused fourth query"],
    )
    assert queries[0] == "How do I regain automation credentials?"
    assert queries[1:] == ["service account reset", "NSH IT recovery"]
    assert len(queries) == 3


def test_rewrite_elimina_duplicado_de_la_original() -> None:
    assert bounded_queries("  Original question  ", ["original QUESTION", "alternate"]) == [
        "Original question",
        "alternate",
    ]


def test_benchmark_exige_y_mide_el_shortlist_editorial(tmp_path, monkeypatch) -> None:
    model_file = tmp_path / "model" / "model.onnx"
    model_file.parent.mkdir()
    model_file.write_bytes(b"fake-onnx")

    class FakeTextCrossEncoder:
        def __init__(self, **kwargs):
            assert kwargs["providers"] == ["CPUExecutionProvider"]

        def rerank(self, query, documents):
            return [float(index) for index, _ in enumerate(documents)]

    monkeypatch.setattr(
        "fastembed.rerank.cross_encoder.TextCrossEncoder",
        FakeTextCrossEncoder,
    )
    candidates = [candidate(f"c{index:02d}") for index in range(12)]
    result = benchmark_cross_encoder(
        "question",
        candidates,
        cache_dir=tmp_path,
        warm_repetitions=30,
    )
    assert result.model_id == "Xenova/ms-marco-MiniLM-L-6-v2"
    assert result.candidate_count == 12 and result.warm_repetitions == 30
    assert result.ranked_chunk_ids[0] == "c11"
    assert result.model_sha256
    assert Path(result.model_file).as_posix() == "model/model.onnx"


def test_sanity_v3_selecciona_pares_predeclarados_sin_mirar_scores() -> None:
    rows = [
        {
            "query_id": query_id,
            "question": f"Question {query_id}",
            "expected_status": "answered",
            "gold_chunk_ids": [f"gold-{query_id}"],
        }
        for query_id in ("q01", "q02", "q03")
    ]
    documents = {
        "q01": ("NSH-HR-101", "NSH-FAC-120"),
        "q02": ("NSH-IT-220", "NSH-FIN-210"),
        "q03": ("NSH-FAC-120", "NSH-TRN-110"),
    }
    chunks = []
    for query_id, (gold_document, unrelated_document) in documents.items():
        chunks.extend(
            [
                CourseChunk(
                    f"gold-{query_id}",
                    gold_document,
                    "northstar-health",
                    ("employee",),
                    2,
                    2,
                    f"Gold passage {query_id}",
                    f"Gold context {query_id}",
                ),
                CourseChunk(
                    f"unrelated-{query_id}",
                    unrelated_document,
                    "northstar-health",
                    ("employee",),
                    1,
                    1,
                    f"Unrelated passage {query_id}",
                    f"Unrelated context {query_id}",
                ),
            ]
        )

    pairs = select_sanity_pairs(rows, list(reversed(chunks)))
    assert [pair.query_id for pair in pairs] == ["q01", "q02", "q03"]
    assert [pair.gold.chunk_id for pair in pairs] == ["gold-q01", "gold-q02", "gold-q03"]
    assert [pair.unrelated.document_id for pair in pairs] == [
        "NSH-FAC-120",
        "NSH-FIN-210",
        "NSH-TRN-110",
    ]
