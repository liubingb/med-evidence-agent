.PHONY: setup run test lint format check

setup:
	uv sync

run:
	uv run python -m med_evidence_agent

test:
	uv run pytest

lint:
	uv run ruff check .

format:
	uv run ruff format .

check:
	uv run ruff check .
	uv run pytest
