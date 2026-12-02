PYTHON := uv run --frozen python

.PHONY: check db-up db-down doctor capture-openai grade

check:
	uv run --frozen ruff check .
	uv run --frozen ruff format --check .
	uv run --frozen pytest -q -m "not integration and not live" tests exercises
	$(PYTHON) scripts/validate_data.py
	$(PYTHON) scripts/validate_artifacts.py --offline

db-up:
	$(PYTHON) -m rag_course.db up

db-down:
	$(PYTHON) -m rag_course.db down

doctor:
	$(PYTHON) -m rag_course.config doctor

capture-openai:
	$(PYTHON) scripts/capture_openai.py --max-usd $${OPENAI_MAX_USD:-0.25}

grade:
	uv run --frozen pytest -q exercises/s01 exercises/s02 exercises/s03 exercises/s04 exercises/s05 exercises/s06 exercises/s07

