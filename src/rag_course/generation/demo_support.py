"""Salida de terminal y captura compartidas solo por las lecciones 5–7."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections.abc import Mapping, Sequence
from functools import wraps
from pathlib import Path
from typing import Any

from rag_course.capture import write_capture_package
from rag_course.config import PROJECT_ROOT, available_memory_mb

ANSI = {
    "green": "\x1b[32m",
    "yellow": "\x1b[33m",
    "cyan": "\x1b[36m",
    "red": "\x1b[31m",
    "bold": "\x1b[1m",
}
RESET = "\x1b[0m"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
HEAVY_LOCK = PROJECT_ROOT / ".coord" / "heavy.lock"
HEAVY_LOCK_STALE_SECONDS = 30 * 60
MIN_CAPTURE_MEMORY_MB = 4000.0


def _acquire_heavy_lock() -> str:
    """Serializa las capturas pesadas y recupera solo locks realmente vencidos."""
    HEAVY_LOCK.parent.mkdir(parents=True, exist_ok=True)
    token = f"{os.getpid()}:{time.time_ns()}"
    while True:
        try:
            descriptor = os.open(HEAVY_LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                age_seconds = time.time() - HEAVY_LOCK.stat().st_mtime
            except FileNotFoundError:
                continue
            if age_seconds > HEAVY_LOCK_STALE_SECONDS:
                try:
                    HEAVY_LOCK.unlink()
                except FileNotFoundError:
                    pass
                else:
                    print("heavy.lock vencido (>30 min): eliminado", flush=True)
                continue
            print(f"heavy.lock ocupado; reintento en 30 s ({age_seconds:.0f} s)", flush=True)
            time.sleep(30)
            continue
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            json.dump({"token": token, "pid": os.getpid(), "created_unix": time.time()}, stream)
            stream.write("\n")
        return token


def _release_heavy_lock(token: str) -> None:
    try:
        payload = json.loads(HEAVY_LOCK.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return
    if payload.get("token") == token:
        HEAVY_LOCK.unlink(missing_ok=True)


def _wait_for_capture_memory() -> float:
    while True:
        available = available_memory_mb()
        if available < 0:
            raise RuntimeError("psutil no pudo medir la memoria disponible para la captura.")
        if available > MIN_CAPTURE_MEMORY_MB:
            return available
        print(f"RAM disponible: {available:.1f} MiB; reintento en 60 s", flush=True)
        time.sleep(60)


def capture_guard(function):
    """Mantiene el lock y el gate de RAM durante toda una captura."""

    @wraps(function)
    def guarded(*args, **kwargs):
        token = _acquire_heavy_lock()
        try:
            available = _wait_for_capture_memory()
            print(f"heavy.lock adquirido · RAM disponible: {available:.1f} MiB", flush=True)
            return function(*args, **kwargs)
        finally:
            _release_heavy_lock(token)

    return guarded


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
