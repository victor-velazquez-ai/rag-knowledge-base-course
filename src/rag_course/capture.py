"""Paquete de evidencia inmutable y espejo editorial por lección."""

from __future__ import annotations

import json
import shutil
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import (
    ARTIFACTS_ROOT,
    DATA_ROOT,
    PROJECT_ROOT,
    VIDEO_ASSETS_ROOT,
    package_versions,
)
from .manifests import build_file_manifest, git_state, sha256_file, write_json


def _data_hash(relative: str) -> str | None:
    path = DATA_ROOT / relative
    if not path.exists():
        return None
    if relative == "corpus-manifest.json":
        return json.loads(path.read_text(encoding="utf-8"))["corpus_hash"]
    return sha256_file(path)


def write_capture_package(
    lesson_id: str,
    *,
    command: str,
    stdout: str,
    stderr: str = "",
    provider: str = "none",
    model_id: str | None = None,
    duration_seconds: float = 0.0,
    key_values: Mapping[str, Any] | None = None,
    artifacts: Mapping[str, Any] | None = None,
    capture_dir: str | Path | None = None,
    stdout_ansi: str | None = None,
    run_extra: Mapping[str, Any] | None = None,
    mirror: bool = True,
) -> Path:
    """Escribe el contrato completo y lo copia al workspace de video."""
    target = Path(capture_dir or ARTIFACTS_ROOT / "captures" / lesson_id)
    target.mkdir(parents=True, exist_ok=True)
    (target / "command.txt").write_text(command.rstrip() + "\n", encoding="utf-8", newline="\n")
    (target / "stdout.txt").write_text(stdout, encoding="utf-8", newline="\n")
    (target / "stderr.txt").write_text(stderr, encoding="utf-8", newline="\n")
    (target / "stdout.ansi").write_text(
        stdout if stdout_ansi is None else stdout_ansi,
        encoding="utf-8",
        newline="\n",
    )

    run = {
        "schema_version": 1,
        "lesson_id": lesson_id,
        "command": command,
        "provider": provider,
        "model_id": model_id,
        "package_versions": package_versions(),
        "corpus_hash": _data_hash("corpus-manifest.json"),
        "eval_hash": _data_hash("eval/golden.jsonl"),
        "database": None,
        **git_state(PROJECT_ROOT),
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "duration_seconds": round(duration_seconds, 6),
        "key_values": dict(key_values or {}),
        **dict(run_extra or {}),
    }
    write_json(target / "run.json", run)

    for relative, value in (artifacts or {}).items():
        output = target / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, Path):
            shutil.copy2(value, output)
        elif isinstance(value, bytes):
            output.write_bytes(value)
        elif isinstance(value, str):
            output.write_text(value, encoding="utf-8", newline="\n")
        else:
            write_json(output, value)

    write_json(target / "manifest.json", build_file_manifest(target))
    if mirror:
        destination = VIDEO_ASSETS_ROOT / lesson_id
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copytree(target, destination, dirs_exist_ok=True)
    return target


def load_run(capture_dir: str | Path) -> dict[str, Any]:
    return json.loads((Path(capture_dir) / "run.json").read_text(encoding="utf-8"))
