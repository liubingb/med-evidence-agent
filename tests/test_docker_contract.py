from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAKEFILE_PATH = PROJECT_ROOT / "Makefile"


def _dockerfile() -> str:
    return (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")


def _dockerignore_patterns() -> set[str]:
    return {
        line.strip()
        for line in (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def test_dockerfile_uses_locked_python_runtime_install() -> None:
    dockerfile = _dockerfile()

    assert (
        "FROM python:3.12-slim-trixie@sha256:"
        "9e869b0816f5537709825b49e62dc86d1c2691eff19b05c1d4dc3a07992cc052" in dockerfile
    )
    assert (
        "COPY --from=ghcr.io/astral-sh/uv:0.11.28@sha256:"
        "0f36cb9361a3346885ca3677e3767016687b5a170c1a6b88465ec14aefec90aa "
        "/uv /uvx /bin/" in dockerfile
    )
    assert "COPY pyproject.toml uv.lock ./" in dockerfile
    assert "COPY README.md ./" in dockerfile
    assert "uv sync --frozen --no-dev --no-install-project" in dockerfile
    assert "uv sync --locked --no-dev --no-editable" in dockerfile
    assert dockerfile.index("COPY pyproject.toml uv.lock ./") < dockerfile.index(
        "uv sync --frozen --no-dev --no-install-project"
    )


def test_dockerfile_runs_fastapi_as_non_root_with_runtime_data() -> None:
    dockerfile = _dockerfile()

    assert "COPY src ./src" in dockerfile
    assert (
        "COPY --chown=10001:10001 data/corpus/pubmed_evidence.jsonl "
        "./data/corpus/pubmed_evidence.jsonl" in dockerfile
    )
    assert "chmod 0555 /app/data /app/data/corpus" in dockerfile
    assert "chmod 0444 /app/data/corpus/pubmed_evidence.jsonl" in dockerfile
    assert "DEEPSEEK_RUN_LOG_PATH=/app/runtime/runs.jsonl" in dockerfile
    assert "LOCAL_EVIDENCE_CORPUS_PATH=/app/data/corpus/pubmed_evidence.jsonl" in dockerfile
    assert "USER 10001:10001" in dockerfile
    assert "STOPSIGNAL SIGTERM" in dockerfile
    assert "HEALTHCHECK --interval=2s --timeout=2s --start-period=5s --retries=5" in dockerfile
    assert "HTTPConnection('127.0.0.1',8000,timeout=1)" in dockerfile
    assert "connection.request('GET','/healthz')" in dockerfile
    assert "curl" not in dockerfile
    assert (
        'CMD ["uvicorn", "med_evidence_agent.api:app", "--host", "0.0.0.0", '
        '"--port", "8000"]' in dockerfile
    )
    assert '"--lifespan", "off"' not in dockerfile
    assert "COPY . " not in dockerfile


def test_dockerignore_excludes_secrets_state_caches_and_historical_materials() -> None:
    patterns = _dockerignore_patterns()

    assert {
        ".git",
        ".venv",
        "**/__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".env",
        ".env.*",
        "**/runs.jsonl",
        ".local",
        "exercises",
        "labs",
        "study_materials",
        "docs/learning-log",
    } <= patterns


def test_makefile_exposes_explicit_container_smoke_target() -> None:
    makefile = MAKEFILE_PATH.read_text(encoding="utf-8")

    assert "container-smoke:" in makefile
    assert "uv run --locked python scripts/smoke_container.py" in makefile
    assert makefile.index("container-smoke:") < makefile.index("test:")
