#!/usr/bin/env sh
set -eu

uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen pytest -q -m "not integration and not live" tests exercises
uv run --frozen python scripts/validate_data.py
uv run --frozen python scripts/validate_artifacts.py --offline
