# AiAgent

个人 Python 与 AI Agent 学习仓库。Python 是 24 周学习计划的唯一主实现语言；主项目是公开医学证据整理 Agent。

## 目标

- 用独立小练习补齐 Python、异步、类型与测试。
- 每两周完成一个可以单独验收的 Sprint Demo。
- 在 `src/med_evidence_agent` 中持续演进同一个 Agent 主项目。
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
├── labs/sprint_02/             # 异步 Agent Loop 与回归测试实验
├── src/med_evidence_agent/     # 24 周持续演进的 Python 主项目与可复用包
├── tests/                      # Python 自动化测试
├── scripts/                    # 辅助脚本
├── docs/                       # 状态、架构、安全、决策与学习记录
├── study_materials/            # 分阶段学习讲义与 AI Agent 面试专稿
├── pyproject.toml
├── .python-version
└── .env.example
```

## AI Agent 面试入口

面试准备统一从 [AI Agent 面试专稿](study_materials/interview/README.md) 开始，不需要从第 1 周重新通读全部
24 周资料。候选人定位是：**8 年后端工作经验，主投中级 AI Agent、AI 应用和 LLM 后端岗位**。

专稿建议按下面顺序使用：

1. 练习 30 秒自我介绍和 90 秒职业介绍；
2. 练习两分钟 AI 项目介绍和五分钟项目深挖；
3. 回答 36 道 Agent 面试题；
4. 手写有界 Agent Loop、timeout、Hit@K/MRR 等代码题；
5. 完成 45 分钟 Agent 系统设计；
6. 练习 4 个 AI 项目 STAR；
7. 用本人真实工作经历填写 3 个生产后端 STAR：生产故障、架构/性能优化、跨团队交付；
8. 按 7 天计划模拟面试，并完成最终检查清单。

只有某个主题回答不稳时，才回对应学习资料：

| 薄弱主题 | 回看资料 |
| --- | --- |
| pytest、fixture、mock、故障回放、Docker、CI、chunk/embedding/index 基础 | [第 4-6 周集中资料](study_materials/weeks_04_06/README.md)；[12 章完整版课程](study_materials/weeks_04_06/full_course/README.md) |
| RAG、chunk、hybrid、rerank、Hit@K、MRR | [第 7-10 周 RAG 与评估](study_materials/weeks_07_10/README.md) |
| LangGraph、checkpoint、interrupt、幂等和恢复 | [第 11-15 周状态与可靠性](study_materials/weeks_11_15/README.md) |
| eval、trace、安全、MCP 和生产化 | [第 16-20 周生产化与 MCP](study_materials/weeks_16_20/README.md) |
| 简历、演示、系统设计和面试表达 | [第 21-24 周作品集与面试](study_materials/weeks_21_24/README.md) |

使用原则：

> 先练面试专稿 → 找出答不稳的问题 → 回专题讲义补知识 → 再回专稿口述和追问。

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

Sprint 01 的五个学习入口：

```bash
# 1. 离线查看 Pydantic 校验，并生成 EvidenceQuery JSON Schema
uv run python labs/sprint_01/pydantic_schema_demo.py

# 2. 离线观察 HTTP 429、超时和非法 JSON；不消耗 Token
uv run python labs/sprint_01/mock_error_demo.py

# 3. 使用 .env 中的配置调用一次真实 DeepSeek
uv run python labs/sprint_01/first_api_call.py

# 4. 离线构造 search_pubmed Tool Call 并校验参数；不发送网络请求
uv run python labs/sprint_01/search_pubmed_tool_call_demo.py

# 5. 运行第二周完整离线 Tool Calls Demo
uv run python labs/sprint_01/tool_registry_demo.py --scenario paper
uv run python labs/sprint_01/tool_registry_demo.py --scenario trial
uv run python labs/sprint_01/tool_registry_demo.py --scenario metadata
uv run python labs/sprint_01/tool_registry_demo.py --scenario invalid
uv run python labs/sprint_01/tool_registry_demo.py --scenario unknown
uv run python labs/sprint_01/tool_registry_demo.py --scenario timeout

# 6. 真实单轮 Tool Call；会消耗 Token，工具结果不会回传模型
uv run python labs/sprint_01/real_single_tool_call.py --tool-choice search_pubmed
uv run python labs/sprint_01/real_single_tool_call.py --tool-choice auto
```

Sprint 02 第 3 周 Day 1-2 的离线 Agent Loop 与流式聚合入口：

```bash
uv run python -m labs.sprint_02.day_01_agent_loop_demo --scenario success
uv run python -m labs.sprint_02.day_01_agent_loop_demo --scenario repeat
uv run python -m labs.sprint_02.day_02_agent_loop_demo --scenario invalid
uv run python -m labs.sprint_02.day_02_agent_loop_demo --scenario unknown
uv run python -m labs.sprint_02.day_02_agent_loop_demo --scenario timeout
uv run python -m labs.sprint_02.day_02_stream_demo
```

这些场景都使用固定 SSE、脚本化 Fake Model 和模拟工具，不读取 API Key、不访问网络。

启动第 1 周最小 API（真实调用会先检查本地每日 Token 预算）：

```bash
uv run uvicorn med_evidence_agent.api:app --reload
```

向 `POST /analyze` 发送一个公开医学检索主题：

```json
{"topic": "2 型糖尿病运动干预的公开证据"}
```

服务启动后，可以重复执行第 1 周的 5 主题真实验收：

```bash
uv run python labs/sprint_01/validate_public_topics.py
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

练习只验证单项知识；通过每周提炼评审后，把可复用代码迁入 `src/med_evidence_agent`，不要把每周 Demo 发展成新的主项目。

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
- 主项目始终放在 `src/med_evidence_agent`。
- 数据、日志与 Prompt 均不得包含真实患者信息、公司内部资料或私密账号信息。
- 涉及症状、诊断、用药或治疗的个体化请求必须安全拒答。
- 提交前运行 `make check`。
