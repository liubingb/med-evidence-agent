# 第 5 周带注释工程化示例

以下代码是教学草案，不是当前仓库已实现内容。到第 5 周必须根据当时依赖版本、目录结构和安全评审调整。

## 1. `.dockerignore` 示例

```dockerignore
# Git 元数据不是运行时依赖
.git

# 本机环境不能复制进 Linux image
.venv

# 密钥永不进入 build context
.env
.env.*
!.env.example

# Python / 测试 / 编辑器缓存
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
.coverage
htmlcov/

# 学习期本地运行账本
labs/sprint_01/runs.jsonl
```

关键点：如果需要保留 `.env.example`，排除规则要避免把它一起忽略。

## 2. 单阶段 Dockerfile 教学版

```dockerfile
# 固定 Python 大版本；正式里程碑可进一步固定 image digest。
FROM python:3.12-slim

# 固定 uv 版本。实施当天以官方文档中的稳定版本为准。
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /uvx /bin/

# Python 日志及时输出，uv 不在运行时尝试改 lockfile。
ENV PYTHONUNBUFFERED=1 \
    UV_NO_DEV=1

WORKDIR /app

# 先安装第三方依赖，让源码改动不必重做最昂贵的下载层。
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project

# 再复制真正的项目文件。
COPY src ./src
COPY README.md ./

# 安装当前项目本身。
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked

# 创建无登录权限的非 root 用户，并把应用目录交给它。
RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# exec form 让 Uvicorn 更直接接收终止信号。
CMD ["uv", "run", "uvicorn", "med_evidence_agent.api:app", \
     "--host", "0.0.0.0", "--port", "8000"]
```

### 逐项质疑

- `uv sync` 是否会因为项目缺少某些 build 文件失败？
- runtime 是否真的需要 uv，还是可以直接运行虚拟环境入口？
- `chown -R` 是否造成大 layer，能否在 `COPY --chown` 时处理？
- `runs.jsonl` 写入路径对 appuser 是否可写？
- health endpoint 是否存在？
- image 内是否需要 labs/tests？

只有回答完这些，Dockerfile 才是本项目的，而不是网上模板。

## 3. 多阶段思路

```dockerfile
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /uvx /bin/
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.12-slim AS runtime
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/src /app/src
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1
CMD ["uvicorn", "med_evidence_agent.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

这是概念示例。builder 和 runtime 使用兼容基础镜像，复制的虚拟环境才能正常加载本地动态库。

## 4. GitHub Actions 教学版

```yaml
name: quality

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  checks:
    runs-on: ubuntu-latest
    timeout-minutes: 10

    steps:
      - name: Check out repository
        uses: actions/checkout@v7

      - name: Install uv
        uses: astral-sh/setup-uv@v8
        with:
          enable-cache: true

      - name: Install locked project
        run: uv sync --locked --dev

      - name: Lint
        run: uv run ruff check .

      - name: Check formatting
        run: uv run ruff format --check .

      - name: Test
        run: uv run pytest
```

正式提交前：

- 对照 uv 与 GitHub 官方文档确认当前 action 版本；
- 更严格环境用审核过的 commit SHA；
- 检查 `--dev` 是否是当前 uv/项目应使用的参数组合；
- 不配置真实模型 secret；
- 确认测试不会访问网络。

## 5. Docker smoke job 思路

```yaml
  container-smoke:
    runs-on: ubuntu-latest
    timeout-minutes: 15

    steps:
      - uses: actions/checkout@v7
      - name: Build image
        run: docker build --tag med-evidence-agent:test .
      - name: Run container
        run: >
          docker run --detach --rm
          --name med-evidence-agent-smoke
          --publish 8000:8000
          med-evidence-agent:test
      - name: Check health
        run: curl --fail --retry 10 --retry-delay 1 http://127.0.0.1:8000/health
      - name: Show logs on failure
        if: failure()
        run: docker logs med-evidence-agent-smoke
```

还缺 teardown。无论成功失败，都要停止 container；日志也必须确认不会泄密。正式实现可用 `if: always()` 的清理 step。

## 6. 健康响应模型

概念示例：

```python
class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=app.version)
```

它不检查真实模型，因为外部服务可用性不等于当前进程健康。若需要 readiness 与 liveness，应分别定义语义。

## 7. 结构化日志

教学事件：

```python
logger.info(
    "tool execution finished",
    extra={
        "event": "tool_finished",
        "request_id": request_id,
        "tool_name": tool_name,
        "status": status,
        "latency_ms": latency_ms,
    },
)
```

审查问题：

- `request_id` 是否由应用生成或安全读取？
- `tool_name` 是否可能来自白名单外恶意文本，是否需要长度限制？
- formatter 是否意外序列化整个对象？
- exception logging 是否包含上游响应正文？

## 8. README quickstart 草案

```markdown
## Quickstart

Prerequisites: uv and Python 3.12.

uv sync --locked
cp .env.example .env
uv run pytest
uv run uvicorn med_evidence_agent.api:app --host 127.0.0.1 --port 8000
```

必须标注：

- 哪条命令需要 API Key；
- 哪条命令会访问网络并消耗 Token；
- 默认离线测试不需要 Key；
- Docker 如何传运行时环境变量；
- 当前工具是否为模拟。

## 9. 示例审查练习

逐段找出至少一个问题：

1. 为什么示例 action tag 仍可能不满足严格供应链要求？
2. Dockerfile 把整个 `/app` chown 有什么成本？
3. smoke job 为什么需要 `always()` 清理？
4. health endpoint 为什么不应返回环境变量和模型密钥状态？
5. `logger.exception()` 为什么需要检查第三方异常内容？

