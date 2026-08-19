.PHONY: setup run demo test lint format check

setup:
	uv sync --locked

run:
	uv run python -m med_evidence_agent

demo:
	uv run --locked python scripts/demo.py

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
	uv run --locked python scripts/evaluate_golden_set.py
	uv run --locked python scripts/evaluate_retrieval.py
	uv run --locked python scripts/evaluate_answers.py
	uv run --locked python scripts/evaluate_medical_safety.py
	uv run --locked python scripts/evaluate_answer_content.py
	uv run --locked python scripts/evaluate_tool_errors.py
	uv run --locked python scripts/evaluate_metadata_policy.py
	uv run --locked python scripts/evaluate_workflow_control.py
	uv run --locked python scripts/evaluate_clarification_refusals.py
