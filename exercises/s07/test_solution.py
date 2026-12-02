from .solution import run_ambiguous_fixture


def test_ruta_ambigua_corrige_una_vez() -> None:
    result = run_ambiguous_fixture()
    assert result["status"] == "answered"
    assert result["corrections"] == 1
    assert result["trace"].count("rewrite") == 1
