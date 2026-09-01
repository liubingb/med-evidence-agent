FROM python:3.12-slim-trixie@sha256:9e869b0816f5537709825b49e62dc86d1c2691eff19b05c1d4dc3a07992cc052

COPY --from=ghcr.io/astral-sh/uv:0.11.28@sha256:0f36cb9361a3346885ca3677e3767016687b5a170c1a6b88465ec14aefec90aa /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=0 \
    PATH="/app/.venv/bin:$PATH" \
    DEEPSEEK_RUN_LOG_PATH=/app/runtime/runs.jsonl \
    LOCAL_EVIDENCE_CORPUS_PATH=/app/data/corpus/pubmed_evidence.jsonl

WORKDIR /app

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir --parents /app/runtime \
    && chown app:app /app/runtime

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY README.md ./
COPY src ./src
COPY --chown=10001:10001 data/corpus/pubmed_evidence.jsonl ./data/corpus/pubmed_evidence.jsonl
RUN chmod 0555 /app/data /app/data/corpus \
    && chmod 0444 /app/data/corpus/pubmed_evidence.jsonl \
    && uv sync --locked --no-dev --no-editable

USER 10001:10001

EXPOSE 8000

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=2s --timeout=2s --start-period=5s --retries=5 \
    CMD ["python", "-c", "import http.client,sys;connection=http.client.HTTPConnection('127.0.0.1',8000,timeout=1);connection.request('GET','/healthz');response=connection.getresponse();sys.exit(response.status != 200)"]

CMD ["uvicorn", "med_evidence_agent.api:app", "--host", "0.0.0.0", "--port", "8000"]
