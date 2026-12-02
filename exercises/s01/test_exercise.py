from pathlib import Path

from exercises.s01.solution import validate_additions

CORPUS_DOCUMENT_IDS = {
    "NSH-HR-101",
    "NSH-IT-220",
    "NSH-IT-520",
    "NSH-COMP-310",
    "NSH-COMP-900",
    "NSH-OPS-410",
    "NSH-FAC-120",
    "PBC-HR-101",
    "PBC-IT-220",
}
CORPUS_CHUNK_IDS = {"northstar-health:NSH-HR-101:2026.1:a57d719ed281:0000"}


def test_gold_additions_have_positive_and_negative_contracts() -> None:
    questions = validate_additions(
        Path(__file__).with_name("golden_additions.jsonl"),
        CORPUS_DOCUMENT_IDS,
        CORPUS_CHUNK_IDS,
    )
    assert [item.query_id for item in questions] == ["q98", "q99"]
    assert questions[1].must_not_retrieve == ["NSH-COMP-900"]
