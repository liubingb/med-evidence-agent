# AiAgent

个人 Python 与 AI Agent 学习仓库。Python 是 24 周学习计划的唯一主实现语言；主项目是公开医学证据整理 Agent。

## 目标

- 用独立小练习补齐 Python、异步、类型与测试。
- 每两周完成一个可以单独验收的 Sprint Demo。
- 在 `projects/med_evidence_agent` 中持续演进同一个 Agent 主项目。
- 逐步加入模型 API、tool calling、RAG、workflow、evaluation 和 MCP。
- 真实 API Token 永不提交到 Git。
- 只使用公开、授权或自行编写的模拟资料；不接入患者数据、公司知识库或内部文档。
- 不提供诊断、个体化用药或治疗建议。

## 目录结构

```text
AiAgent/
├── AGENTS.md                  # 跨会话开发规则与交接要求
├── exercises/                  # Python 单项练习
├── labs/module_00_python/      # Python 基础综合验收 Demo
├── labs/sprint_01/             # 两周 Sprint 独立验收 Demo
├── projects/med_evidence_agent/# 24 周持续演进的 Python 主项目
├── src/med_evidence_agent/     # 可复用 Python 包代码
├── tests/                      # Python 自动化测试
├── scripts/                    # 辅助脚本
├── docs/                       # 状态、架构、安全、决策与学习记录
├── pyproject.toml
├── .python-version
└── .env.example
```

## 本地启动

先安装 `uv`，然后执行：

```bash
cd /Users/admin/workFile/AiAgent
uv python install 3.12
uv sync
cp .env.example .env
uv run python -m med_evidence_agent
uv run pytest
```

常用命令：

```bash
make setup     # 创建环境并安装依赖
make run       # 运行 Python 包入口
make test      # 执行测试
make format    # 格式化代码
make check     # lint + test
```

## 推荐练习顺序

1. `exercises/01_syntax`
2. `exercises/02_collections`
3. `exercises/03_functions`
4. `exercises/04_oop`
5. `exercises/05_exceptions_modules`
6. `exercises/06_asyncio`
7. `exercises/07_http_api`
8. `exercises/08_pydantic`
9. `exercises/09_fastapi`
10. `exercises/10_pytest`

练习只验证单项知识；通过后，把可复用代码迁入 `src/` 或 `projects/med_evidence_agent`，不要把每周 Demo 发展成新的主项目。

## 多会话协作

24 周保持同一个主项目，但不依赖一个超长聊天会话。新会话先阅读：

1. [`AGENTS.md`](AGENTS.md)
2. [`docs/project-status.md`](docs/project-status.md)
3. [`docs/roadmap.md`](docs/roadmap.md)
4. [`docs/architecture.md`](docs/architecture.md)
5. [`docs/data-boundary.md`](docs/data-boundary.md)
6. 当前 `labs/sprint_xx/README.md`

每次编码会话结束时更新项目状态和当前 Sprint 验收结果；架构或重要技术取舍发生变化时，再更新架构与 [`docs/decisions/`](docs/decisions/)。Git、代码和这些文档是长期上下文，聊天记录只用于本次协作。

## 约定

- 密钥只写入 `.env`。
- 每个练习保留固定输入输出。
- 每个 Sprint Demo 至少覆盖正常、非法输入和超时路径。
- 主项目始终放在 `projects/med_evidence_agent`。
- 数据、日志与 Prompt 均不得包含真实患者信息、公司内部资料或私密账号信息。
- 涉及症状、诊断、用药或治疗的个体化请求必须安全拒答。
- 提交前运行 `make check`。
