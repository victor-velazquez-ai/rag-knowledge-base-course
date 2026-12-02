import json

from rag_course.capture import write_capture_package
from rag_course.manifests import verify_file_manifest


def test_capture_escribe_contrato_y_hashes(tmp_path) -> None:
    target = write_capture_package(
        "rag-test",
        command="uv run demo",
        stdout="ok\n",
        capture_dir=tmp_path / "capture",
        artifacts={"result.json": {"ok": True}},
        mirror=False,
    )
    assert verify_file_manifest(target) == []
    run = json.loads((target / "run.json").read_text(encoding="utf-8"))
    assert run["lesson_id"] == "rag-test"
    assert (target / "stdout.ansi").read_text(encoding="utf-8") == "ok\n"
