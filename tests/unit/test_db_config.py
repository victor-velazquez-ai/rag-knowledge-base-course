from __future__ import annotations

from rag_course import db


def test_configured_database_url_does_not_start_embedded(monkeypatch) -> None:
    expected = "postgresql+psycopg://rag:rag@127.0.0.1:55432/rag_course"
    monkeypatch.setenv("RAG_DATABASE_URL", expected)
    monkeypatch.setattr(
        db,
        "start_database",
        lambda **_: (_ for _ in ()).throw(AssertionError("no debe iniciar embedded")),
    )
    assert db.database_url() == expected
    with db.database() as actual:
        assert actual == expected
    assert db.stop_database() is False
