.PHONY: setup run demo container-smoke test lint format check

setup:
	uv sync --locked

run:
	uv run python -m med_evidence_agent

demo:
	uv run --locked python scripts/demo.py

container-smoke:
	uv run --locked python scripts/smoke_container.py

test:
	uv run pytest

lint:
	uv run ruff check .

format:
	uv run ruff format .

check:
	uv run --locked ruff check .
	uv run --locked ruff format --check .
	uv run --locked pytest
	uv run --locked python scripts/evaluate_suite.py
