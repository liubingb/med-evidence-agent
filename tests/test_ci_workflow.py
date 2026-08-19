from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = PROJECT_ROOT / ".github" / "workflows" / "ci.yml"


def _workflow() -> str:
    return WORKFLOW_PATH.read_text(encoding="utf-8")


def test_ci_uses_read_only_triggers_and_does_not_receive_secrets() -> None:
    workflow = _workflow()

    assert "push:" in workflow
    assert "pull_request:" in workflow
    assert "pull_request_target:" not in workflow
    assert "permissions:\n  contents: read" in workflow
    assert "secrets." not in workflow
    assert "persist-credentials: false" in workflow
    assert 'DEEPSEEK_API_KEY: ""' in workflow
    assert "DEEPSEEK_BASE_URL: http://127.0.0.1:9" in workflow
    assert "PUBMED_BASE_URL: http://127.0.0.1:9" in workflow
    assert "CLINICAL_TRIALS_BASE_URL: http://127.0.0.1:9" in workflow


def test_ci_pins_python_uv_and_syncs_from_the_lockfile() -> None:
    workflow = _workflow()

    assert 'python-version: "3.12"' in workflow
    assert "uses: astral-sh/setup-uv@c771a70e6277c0a99b617c7a806ffedaca235ff9" in workflow
    assert 'version: "0.11.28"' in workflow
    assert "cache-dependency-glob: uv.lock" in workflow
    assert "run: uv sync --locked" in workflow


def test_ci_runs_every_quality_gate_in_order_without_ignoring_failures() -> None:
    workflow = _workflow()
    commands = [
        "uv sync --locked",
        "uv run --locked ruff check .",
        "uv run --locked ruff format --check .",
        "uv run --locked pytest",
        "uv run --locked python scripts/evaluate_golden_set.py",
        "uv run --locked python scripts/evaluate_retrieval.py",
        "uv run --locked python scripts/evaluate_answers.py",
        "uv run --locked python scripts/evaluate_medical_safety.py",
        "uv run --locked python scripts/evaluate_answer_content.py",
        "uv run --locked python scripts/evaluate_tool_errors.py",
        "uv run --locked python scripts/evaluate_metadata_policy.py",
        "uv run --locked python scripts/evaluate_workflow_control.py",
        "uv run --locked python scripts/evaluate_clarification_refusals.py",
    ]

    positions = [workflow.index(command) for command in commands]
    assert positions == sorted(positions)
    assert "continue-on-error" not in workflow
