"""Reconstruye el caché base de embeddings bajo el ledger compartido."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

from rag_course.budget import COURSE_HARD_CAP_USD, OpenAILedger


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-usd", type=float, default=0.25)
    args = parser.parse_args()
    if not 0 < args.max_usd <= COURSE_HARD_CAP_USD:
        parser.error(f"--max-usd debe estar entre 0 y {COURSE_HARD_CAP_USD:.2f}.")

    before = OpenAILedger().snapshot()
    environment = os.environ.copy()
    environment["OPENAI_COURSE_LIMIT_USD"] = str(args.max_usd)
    completed = subprocess.run(
        [sys.executable, "scripts/build_embeddings.py"],
        check=False,
        env=environment,
    )
    after = OpenAILedger().snapshot()
    delta = round(after["total_cost_usd"] - before["total_cost_usd"], 10)
    print(
        json.dumps(
            {
                "returncode": completed.returncode,
                "live_calls": after["call_count"] - before["call_count"],
                "cost_delta_usd": delta,
                "ledger_total_usd": after["total_cost_usd"],
                "max_usd": args.max_usd,
            },
            indent=2,
        )
    )
    if completed.returncode or delta > args.max_usd:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
