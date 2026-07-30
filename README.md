# AiAgent

个人 Python 与 AI Agent 学习仓库。Python 是 24 周学习计划的唯一主实现语言；主项目是公开医学证据整理 Agent。

当前为准备面试，开发节奏已切换为[20 天面试 MVP 纵向交付](docs/interview-mvp-plan.md)：优先完成真实公开
数据、统一证据模型、最小 RAG、eval/trace、Docker/CI 和演示闭环；24 周路线继续作为知识地图。

## 目标

- 只在 `src/med_evidence_agent` 中持续演进一个可运行、可测试、可演示的 Agent 主项目。
- 在约 20 天内完成真实公开数据、Agent Loop、最小 RAG、引用校验、eval/trace、Docker 和 CI 纵向闭环。
- `exercises/`、`labs/` 和 24 周材料只作为历史参考，不再作为当前开发门槛。
- 真实 API Token 永不提交到 Git。
- 只使用公开、授权或自行编写的模拟资料；不接入患者数据、公司知识库或内部文档。
- 不提供诊断、个体化用药或治疗建议。

## 目录结构

```text
AiAgent/
├── AGENTS.md                  # 跨会话开发规则与交接要求
├── exercises/                  # 已冻结的历史 Python 练习
├── labs/                       # 已冻结的历史 Sprint 实验
├── src/med_evidence_agent/     # 当前唯一主项目与可复用包
├── tests/                      # 主项目自动化测试
├── scripts/                    # 数据、索引、eval、smoke 与运维命令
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

### 第 4-6 周面试复习摘要

下面内容直接放在本 README 中，不需要切换到其他对话才能看到。它们是预习和面试复习材料，不代表对应代码、
Docker、CI 或 RAG 验收已经完成。

#### 第 4 周：FastAPI、pytest 与故障回放

目标：证明 Agent 的正常、异常和安全路径可以离线、稳定、重复验证。

必须掌握：

- 单元测试验证参数校验、调用指纹、错误映射和预算；
- 组件测试使用 Fake Model + ToolRegistry + Agent Loop；
- API 集成测试使用 FastAPI dependency override 和 HTTPX `ASGITransport`；
- fixture 管理测试前置条件和清理，`tmp_path` 隔离临时文件；
- mock 只替换网络、时间、文件位置、模型和慢工具等不稳定边界；
- monkeypatch 临时修改环境变量或被测模块实际查找的对象；
- 参数化展示合法、非法、timeout、重复调用和最大步数矩阵；
- 异常 trace 只保存 case ID、固定输入编号、状态和步骤，不保存敏感正文。

面试核心表达：

> Agent 测试不能只断言 HTTP 200。还要验证响应合同、工具执行次数、错误终态、任务取消、最大步数、重复副作用
> 和日志脱敏。真实模型验收用于确认 provider 兼容性，不能代替确定性的离线自动测试。

需要能够回答：

1. fixture 与 helper function 的区别；
2. 为什么 patch 错导入位置会调用到真实函数；
3. dependency override 与 monkeypatch 各适合什么；
4. timeout 测试为什么必须确认任务取消；
5. Agent trace 怎样同时满足回放和隐私要求。

#### 第 5 周：Docker、CI 与工程化收口

目标：让项目离开本人电脑后仍可安装、启动、检查和演示。

三层可复现性：

| 层次 | 载体 | 解决的问题 |
| --- | --- | --- |
| Python 依赖 | `pyproject.toml` + `uv.lock` | 安装哪组固定依赖 |
| 运行环境 | Dockerfile + image | 使用什么 Python、OS 和系统依赖 |
| 自动验收 | CI workflow | 每次提交执行哪些检查 |

必须掌握：

- Dockerfile 固定 Python 3.12 和 `uv`，使用 `uv sync --locked`；
- 先复制 lockfile 安装依赖，再复制源码以利用构建缓存；
- 使用非 root 用户和 exec form `CMD`；
- `.dockerignore` 排除 `.env`、`.git`、缓存和本地运行账本；
- 密钥只在容器运行时注入，不进入 image、build argument 或日志；
- 日志写 stdout/stderr，健康检查不调用昂贵模型；
- CI 依次执行 locked sync、Ruff、format check、pytest，可选 Docker smoke test；
- 测试默认不使用生产密钥，真实模型验收单独手工触发并设置预算。

面试核心表达：

> `uv.lock`、Docker 和 CI 分别保证依赖、运行环境和自动验收，三者不能互相替代。缓存只负责提速，不是正确性
> 来源；真实模型调用有成本和波动，不应该放进每次 push 的阻断测试。

#### 第 6 周：RAG、BGE-M3、pgvector 与 BM25

目标：用少量公开或明确授权资料完成可重建、可比较的最小检索实验。

最小链路：

```text
公开资料
  -> loader + 来源 metadata
  -> 清洗与确定性 chunk
  -> BGE-M3 dense embedding
  -> pgvector 保存文本、metadata 与向量
  -> query 使用同一模型向量化
  -> exact top-k 检索
  -> 与 BM25 baseline 比较
```

必须掌握：

- document 保存 `source_id`、URL、发布日期、许可、checksum 和语言；
- chunk 保存稳定 ID、原 source ID、顺序、文本、模型版本和 chunking version；
- chunk 大小和 overlap 由固定查询的命中、上下文和成本实验决定；
- 文档与 query 使用相同 embedding 模型、版本和归一化；
- pgvector 的 L2、inner product、cosine distance 不能混用；
- 10-50 篇小数据先使用 exact search，不急着上 HNSW/IVFFlat；
- BM25 是精确术语、缩写和编号的重要 baseline，不是落后的摆设；
- top-k 不等于相关，需要固定 query 和预期 `source_id`；
- 初期至少观察 Hit@1/3/5、重复 chunk、语言差异和索引重建稳定性。

面试核心表达：

> RAG 不是把文件丢进向量库。loader、chunk、embedding、index、query 和 top-k 每一步都需要明确合同、版本和
> 失败处理。当前项目尚未完成真实 RAG，因此这些属于设计与预习；完成真实索引和评估报告后才能称为项目经验。

第 4-6 周完整内容仍保留在：

- [集中资料与阅读顺序](study_materials/weeks_04_06/README.md)
- [第 4 周完整测试讲义](study_materials/weeks_04_06/week_04_testing.md)
- [第 5 周完整工程化讲义](study_materials/weeks_04_06/week_05_engineering.md)
- [第 6 周完整 RAG 索引讲义](study_materials/weeks_04_06/week_06_rag_indexing.md)
- [12 章完整版课程](study_materials/weeks_04_06/full_course/README.md)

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

Sprint 02 第 3 周保留的离线 Agent Loop 与流式聚合入口：

```bash
uv run python -m labs.sprint_02.day_01_agent_loop_demo --scenario success
uv run python -m labs.sprint_02.day_01_agent_loop_demo --scenario repeat
uv run python -m labs.sprint_02.day_02_agent_loop_demo --scenario invalid
uv run python -m labs.sprint_02.day_02_agent_loop_demo --scenario unknown
uv run python -m labs.sprint_02.day_02_agent_loop_demo --scenario timeout
uv run python -m labs.sprint_02.day_02_stream_demo
```

这些场景都使用固定 SSE、脚本化 Fake Model 和模拟工具，不读取 API Key、不访问网络；Loop 控制流直接复用
`src/med_evidence_agent/agent_loop.py`。

启动 API（真实调用会在每次模型决策前检查本地每日 Token 预算）：

```bash
# 建议在 .env 中填写有效联系邮箱，供 NCBI E-utilities 按官方规则识别调用方
PUBMED_EMAIL=your-public-contact@example.com
uv run uvicorn med_evidence_agent.api:app --reload
```

向 `POST /analyze` 发送一个公开医学检索主题，会进入最多 3 次模型决策的异步 Agent Loop：

```json
{"topic": "2 型糖尿病运动干预的公开证据"}
```

`search_pubmed` 已连接公开 NCBI ESearch + EFetch：先取得 PMID，再返回经过 `EvidenceRecord` 校验的来源
ID、公开 URL、标题、摘要和发布日期。网络、timeout、HTTP 与响应格式错误只以稳定脱敏 observation 回传；
`search_trials` 和 `get_source_metadata` 后端仍返回 `tool_unavailable`。第 1 周的单轮结构化能力保留在
`POST /structure`。

服务启动后，可以重复执行第 1 周的 5 主题结构化验收：

```bash
uv run python labs/sprint_01/validate_public_topics.py
```

## 历史练习入口（已冻结）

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

这些练习只保留为历史学习资料。当前不继续完成练习、不新增 Sprint Demo，也不执行实验代码迁移；所有新能力
直接进入 `src/med_evidence_agent/` 并在 `tests/` 验收。

## 多会话协作

面试 MVP 保持同一个主项目，但不依赖一个超长聊天会话。新会话先阅读：

1. [`AGENTS.md`](AGENTS.md)
2. [`docs/project-status.md`](docs/project-status.md)
3. [`docs/interview-mvp-plan.md`](docs/interview-mvp-plan.md)
4. [`docs/architecture.md`](docs/architecture.md)
5. [`docs/data-boundary.md`](docs/data-boundary.md)

每次编码会话结束时更新项目状态；达成里程碑、架构或重要技术取舍发生变化时，再更新面试计划、架构与
[`docs/decisions/`](docs/decisions/)。Git、代码和这些文档是长期上下文，聊天记录只用于本次协作。

## 约定

- 密钥只写入 `.env`。
- 主项目始终放在 `src/med_evidence_agent`。
- 项目能力必须覆盖相称的正常、异常、安全和资源边界测试。
- 不在 `exercises/` 或 `labs/` 新增当前功能实现。
- 数据、日志与 Prompt 均不得包含真实患者信息、公司内部资料或私密账号信息。
- 涉及症状、诊断、用药或治疗的个体化请求必须安全拒答。
- 提交前运行 `make check`。
