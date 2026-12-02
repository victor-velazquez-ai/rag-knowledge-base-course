"""Argumentos uniformes para los 21 demos."""

from __future__ import annotations

import argparse
from pathlib import Path

from .config import ARTIFACTS_ROOT


def demo_parser(
    lesson_id: str,
    *,
    accepts_provider: bool = False,
    accepts_offline: bool = True,
) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=f"Demo reproducible {lesson_id}")
    parser.add_argument(
        "--capture-dir",
        type=Path,
        default=ARTIFACTS_ROOT / "captures" / lesson_id,
    )
    if accepts_provider:
        parser.add_argument(
            "--provider",
            choices=("openai", "claude-sub", "anthropic"),
            default=None,
        )
    if accepts_offline:
        parser.add_argument("--offline", action="store_true")
    return parser


def canonical_demo_command(lesson_id: str, capture_dir: str | Path) -> str:
    module = lesson_id.replace("-", "_")
    return f"uv run --frozen python -m rag_course.demos.{module} --capture-dir {capture_dir}"
