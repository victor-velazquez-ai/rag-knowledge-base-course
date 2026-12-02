$ErrorActionPreference = "Stop"

uv run --frozen ruff check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

uv run --frozen ruff format --check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

uv run --frozen pytest -q -m "not integration and not live" tests exercises
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

uv run --frozen python scripts/validate_data.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

uv run --frozen python scripts/validate_artifacts.py --offline
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
