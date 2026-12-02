"""Salida de terminal y captura compartidas solo por las lecciones 5–7."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from rag_course.capture import write_capture_package

ANSI = {
    "green": "\x1b[32m",
    "yellow": "\x1b[33m",
    "cyan": "\x1b[36m",
    "red": "\x1b[31m",
    "bold": "\x1b[1m",
}
RESET = "\x1b[0m"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def terminal_output(lines: Sequence[tuple[str | None, str]]) -> tuple[str, str]:
    ansi = "\n".join(
        f"{ANSI.get(colour, '')}{text}{RESET if colour else ''}" for colour, text in lines
    )
    ansi += "\n"
    return ANSI_RE.sub("", ansi), ansi


def exact_command(lesson_id: str) -> str:
    module = lesson_id.replace("-", "_")
    arguments = " ".join(_quote(argument) for argument in sys.argv[1:])
    base = f"uv run --frozen python -m rag_course.demos.{module}"
    return f"{base} {arguments}".rstrip()


def _quote(value: str) -> str:
    if not value or any(character.isspace() for character in value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


def json_text(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def emit_capture(
    lesson_id: str,
    *,
    capture_dir: Path,
    lines: Sequence[tuple[str | None, str]],
    artifacts: Mapping[str, Any],
    key_values: Mapping[str, Any],
    duration_seconds: float,
    provider: str = "none",
    model_id: str | None = None,
    run_extra: Mapping[str, Any] | None = None,
    mirror: bool = True,
) -> Path:
    stdout, stdout_ansi = terminal_output(lines)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(stdout, end="")
    return write_capture_package(
        lesson_id,
        command=exact_command(lesson_id),
        stdout=stdout,
        stdout_ansi=stdout_ansi,
        provider=provider,
        model_id=model_id,
        duration_seconds=duration_seconds,
        key_values=key_values,
        artifacts=artifacts,
        capture_dir=capture_dir,
        run_extra=run_extra,
        mirror=mirror,
    )
