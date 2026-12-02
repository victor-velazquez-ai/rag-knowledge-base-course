"""Recaptura los 21 demos en orden, un proceso a la vez."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import UTC, datetime

from rag_course.budget import OpenAILedger
from rag_course.config import ARTIFACTS_ROOT, PROJECT_ROOT, available_memory_mb
from rag_course.manifests import git_state, write_json

LESSONS = (
    "rag-1-1",
    "rag-1-2",
    "rag-2-1",
    "rag-2-2",
    "rag-2-3",
    "rag-2-4",
    "rag-3-1",
    "rag-3-2",
    "rag-3-3",
    "rag-3-4",
    "rag-3-5",
    "rag-4-1",
    "rag-4-2",
    "rag-4-3",
    "rag-5-1",
    "rag-5-2",
    "rag-5-3",
    "rag-6-1",
    "rag-6-2",
    "rag-7-1",
    "rag-7-2",
)
OPENAI_PROVIDER_FLAG = {"rag-3-3", "rag-3-4", "rag-4-2", "rag-7-1"}
SELECTABLE_PROVIDER_FLAG = {"rag-6-1", "rag-6-2", "rag-7-2"}
# La comprobación es barata y evita que una captura ligera se solape por error
# con un proceso pesado externo en la laptop de grabación.
MEMORY_GATED = set(LESSONS)


def wait_for_memory(minimum_mb: float = 3500.0) -> float:
    """Espera sin solapar benchmarks cuando la laptop tiene poca RAM libre."""
    while True:
        available = available_memory_mb()
        if available < 0 or available > minimum_mb:
            return available
        print(f"RAM disponible: {available:.0f} MiB; esperando 60 s...", flush=True)
        time.sleep(60)


def lesson_command(lesson_id: str, provider: str) -> list[str]:
    module = lesson_id.replace("-", "_")
    command = [
        "uv",
        "run",
        "--frozen",
        "python",
        "-m",
        f"rag_course.demos.{module}",
    ]
    if lesson_id in OPENAI_PROVIDER_FLAG:
        command.extend(("--provider", "openai"))
    elif lesson_id in SELECTABLE_PROVIDER_FLAG:
        command.extend(("--provider", provider))
    command.extend(("--capture-dir", f"artifacts/captures/{lesson_id}"))
    return command


def _selected_lessons(values: list[str] | None, parser: argparse.ArgumentParser) -> list[str]:
    requested = {
        lesson_id.strip()
        for value in values or []
        for lesson_id in value.split(",")
        if lesson_id.strip()
    }
    unknown = requested - set(LESSONS)
    if unknown:
        parser.error(f"Lecciones desconocidas: {', '.join(sorted(unknown))}")
    return [lesson for lesson in LESSONS if not requested or lesson in requested]


def _claude_calls(lesson_id: str) -> int:
    run_path = ARTIFACTS_ROOT / "captures" / lesson_id / "run.json"
    if not run_path.exists():
        return 0
    run = json.loads(run_path.read_text(encoding="utf-8"))
    if run.get("provider") != "claude-sub":
        return 0
    attempts = run.get("generation_attempts")
    if attempts is None:
        attempts = run.get("key_values", {}).get("generator_calls", 0)
    return int(attempts or 0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider",
        choices=("openai", "claude-sub", "anthropic"),
        default="claude-sub",
        help="Proveedor para rag-6-1, rag-6-2 y rag-7-2.",
    )
    parser.add_argument(
        "--only",
        nargs="*",
        metavar="LESSON_ID",
        help="IDs separados por espacios o comas; sin este flag ejecuta los 21.",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    lessons = _selected_lessons(args.only, parser)

    started = datetime.now(UTC)
    ledger_before = OpenAILedger().snapshot()
    results: list[dict[str, object]] = []
    claude_calls = 0
    for position, lesson_id in enumerate(lessons, start=1):
        command = lesson_command(lesson_id, args.provider)
        print(f"[{position:02d}/{len(lessons)}] {' '.join(command)}", flush=True)
        if args.dry_run:
            continue
        available_mb = wait_for_memory() if lesson_id in MEMORY_GATED else available_memory_mb()
        lesson_started = time.perf_counter()
        completed = subprocess.run(command, cwd=PROJECT_ROOT, check=False)
        result = {
            "lesson_id": lesson_id,
            "command": command,
            "returncode": completed.returncode,
            "duration_seconds": round(time.perf_counter() - lesson_started, 6),
            "available_memory_mb_before": available_mb,
        }
        results.append(result)
        claude_calls += _claude_calls(lesson_id)

    if args.dry_run:
        return

    environment = subprocess.run(
        [sys.executable, "scripts/build_environment.py"],
        cwd=PROJECT_ROOT,
        check=False,
    )
    ledger_after = OpenAILedger().snapshot()
    failures = [item for item in results if item["returncode"] != 0]
    summary = {
        "schema_version": 1,
        "started_utc": started.isoformat(),
        "finished_utc": datetime.now(UTC).isoformat(),
        "provider_for_generation_lessons": args.provider,
        "git": git_state(PROJECT_ROOT),
        "lessons": results,
        "failed_lessons": [item["lesson_id"] for item in failures],
        "environment_returncode": environment.returncode,
        "openai_live_calls": ledger_after["call_count"] - ledger_before["call_count"],
        "openai_cost_delta_usd": round(
            ledger_after["total_cost_usd"] - ledger_before["total_cost_usd"], 10
        ),
        "openai_ledger_total_usd": ledger_after["total_cost_usd"],
        "claude_sub_calls": claude_calls,
    }
    write_json(ARTIFACTS_ROOT / "capture-all-summary.json", summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if failures or environment.returncode:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
