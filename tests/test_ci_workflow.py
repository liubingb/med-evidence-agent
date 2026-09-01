from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = PROJECT_ROOT / ".github" / "workflows" / "ci.yml"
SMOKE_SCRIPT_PATH = PROJECT_ROOT / "scripts" / "smoke_container.py"
SMOKE_MODULE_PATH = PROJECT_ROOT / "src" / "med_evidence_agent" / "container_smoke.py"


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


def test_ci_runs_quality_and_container_gates_in_order_without_ignoring_failures() -> None:
    workflow = _workflow()
    commands = [
        "uv sync --locked",
        "uv run --locked ruff check .",
        "uv run --locked ruff format --check .",
        "uv run --locked pytest",
        "uv run --locked python scripts/evaluate_suite.py",
        "uv run --locked python scripts/smoke_container.py",
    ]

    positions = [workflow.index(command) for command in commands]
    assert positions == sorted(positions)
    assert "continue-on-error" not in workflow
    assert workflow.count("scripts/evaluate_") == 1


def test_ci_container_smoke_uses_the_project_entrypoint_without_secrets() -> None:
    workflow = _workflow()
    smoke_script = SMOKE_SCRIPT_PATH.read_text(encoding="utf-8")
    smoke_module = SMOKE_MODULE_PATH.read_text(encoding="utf-8")

    assert "Build and smoke locked container" in workflow
    assert workflow.count("scripts/smoke_container.py") == 1
    assert "docker build" not in workflow
    assert "docker run" not in workflow
    assert "--env-file" not in workflow
    assert "run_container_smoke" in smoke_script
    assert "return 0 if report.passed else 1" in smoke_script
    assert 'CONTAINER_SMOKE_SCHEMA_VERSION = "container-smoke-v4"' in smoke_module
    assert 'HEALTH_SCHEMA_VERSION = "health-v1"' in smoke_module
    assert "_wait_for_healthz(" in smoke_module
    assert "_check_openapi(" in smoke_module
    assert "_wait_for_container_health(" in smoke_module
    assert "_stop_and_verify_container(runner, container_name)" in smoke_module
    assert 'RUNTIME_IMAGE_CONTENT_SCHEMA_VERSION = "runtime-image-content-v1"' in smoke_module
    assert "run_runtime_image_content_audit(runner, container_name)" in smoke_module
