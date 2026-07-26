# Sprint 01 - DeepSeek 首次 API 调用

这个练习完成一次真实的 DeepSeek 调用：让模型把一个公开医学资料检索主题解析为固定 JSON，通过 Pydantic `EvidenceQuery` 校验，并记录本次调用的模型、Schema 名称、请求标识、耗时、`usage` 和错误码。

## 第 1 周快速回顾

第 1 周完成了“公开医学主题 → FastAPI → Token 预算 → DeepSeek → Pydantic 结构化结果 → 安全日志”的最小闭环。它仍然是一次模型调用的结构化分析服务，不是完整 Agent。

### 服务如何启动

执行 `uv run uvicorn med_evidence_agent.api:app --reload` 后，启动链路是：

```text
uv 读取 pyproject.toml 和项目虚拟环境
  ↓
运行 Uvicorn ASGI Server
  ↓
导入 med_evidence_agent.api 模块
  ↓
取得 api.py 中的 app = FastAPI(...)
  ↓
@app.post("/analyze") 注册路由
  ↓
监听 http://127.0.0.1:8000
```

这里只是完成服务加载和端口监听，不会在启动时调用 DeepSeek。只有收到 `POST /analyze` 请求后才进入业务链路。

### `/analyze` 请求调用链

```text
POST /analyze {"topic": "公开医学主题"}
  ↓
FastAPI 匹配 api.analyze()
  ↓
AnalyzeRequest：校验长度、额外字段和明显敏感输入
  ↓
Depends(get_analyzer)：组装 Settings、RunRecorder、DailyTokenBudget、DeepSeekClient
  ↓
EvidenceAnalyzer.analyze(topic)
  ├─ DailyTokenBudget.ensure_available()
  │    └─ RunRecorder.total_tokens_for_date() 读取 UTC 当日用量
  ├─ DeepSeekClient.analyze(topic)
  │    ├─ 构造 JSON Schema Prompt 和 HTTP 请求
  │    ├─ POST DeepSeek /chat/completions
  │    └─ EvidenceQuery.model_validate_json() 校验模型输出
  └─ RunRecorder.record_success() 写入成功元数据
  ↓
EvidenceQueryResult
  ↓
FastAPI 序列化为 HTTP 200 JSON 响应
```

如果预算耗尽、HTTP 出错、网络超时或输出校验失败，`EvidenceAnalyzer` 会调用 `record_error()` 记录安全错误元数据；`api.py` 再把错误转换成 HTTP 429、502 或 504。日志不保存 API Key、完整 Prompt、模型回答正文或上游错误消息。

命令行实验 `first_api_call.py` 也调用同一个 `EvidenceAnalyzer`，因此 CLI 和 HTTP 接口没有保留两套重复实现。

### 核心文件职责

| 文件 | 主要职责 | 在调用链中的位置 |
| --- | --- | --- |
| `src/med_evidence_agent/settings.py` | 从 `.env` 读取 API Key、模型、超时、`max_tokens`、每日预算和日志路径 | 所有对象的配置入口 |
| `src/med_evidence_agent/api.py` | 创建 FastAPI、定义 `POST /analyze`、校验 HTTP 输入、组装依赖并映射错误状态码 | HTTP 入口和出口 |
| `src/med_evidence_agent/analyzer.py` | 按“预算检查 → 模型调用 → 运行记录”编排一次分析 | 应用服务层 |
| `src/med_evidence_agent/deepseek_client.py` | 构造 DeepSeek 请求、发送 HTTP、提取内容并触发 Pydantic 校验 | 外部模型适配层 |
| `src/med_evidence_agent/models.py` | 定义 `EvidenceQuery`、`EvidenceQueryResult`、`TokenUsage` 和 JSON Schema | 输入输出数据合同 |
| `src/med_evidence_agent/run_log.py` | 写入安全 JSONL 账本，并累计 UTC 当日 `total_tokens` | 预算数据和运行记录 |
| `src/med_evidence_agent/errors.py` | 统一 HTTP、网络、超时、响应和预算错误 | 稳定错误合同 |
| `labs/sprint_01/first_api_call.py` | 通过命令行执行一次真实调用 | CLI 学习入口 |
| `labs/sprint_01/validate_public_topics.py` | 通过真实 HTTP `/analyze` 验证 5 个固定公开主题 | 真实验收入口 |
| `tests/` | 使用 Mock/ASGITransport 验证成功、错误、安全和预算路径 | 离线回归保障 |

### 本周完成结果

- 使用 HTTPX 调用 DeepSeek，设置超时和 `max_tokens`，记录 request ID、延迟与 Token `usage`。
- 使用 Pydantic 限制 `research_topic`、`question_type` 和 `search_keywords`，并生成 JSON Schema。
- 统一处理 HTTP、网络、超时、空输出、非法 JSON 和 Schema 不匹配。
- 按 UTC 当天累计成功调用的 `total_tokens`；达到默认 50000 Token 预算后，在请求前拒绝调用。
- 使用故意错误的 API Key 完成真实 HTTP 401 验收，确认日志不保存密钥或上游错误消息。
- 建立最小 FastAPI `POST /analyze`，复用同一套预算、DeepSeek 调用、校验和日志逻辑。
- 通过真实 HTTP 接口验证 5 个固定公开医学主题，结果 5/5 成功，共消耗 3060 Token。
- Ruff、格式检查和 25 个自动化测试全部通过；可复用能力已迁入 `src/med_evidence_agent/`。

### 当前能力边界

当前接口只负责把公开医学主题解析成检索意图，不会真正搜索论文或指南，也不会给出医学结论。当前没有 Tool Calling、检索工具、RAG、记忆或 Agent Loop；这些能力按后续周次逐步加入。

## 运行

先运行两个不联网、不消耗 Token 的 Demo：

```bash
# 生成 evidence_query.schema.json，演示合法和非法输出
uv run python labs/sprint_01/pydantic_schema_demo.py

# 模拟 HTTP 429、读取超时和非法 JSON
uv run python labs/sprint_01/mock_error_demo.py
```

确认离线 Demo 后，再执行一次真实调用：

```bash
uv run python labs/sprint_01/first_api_call.py
```

密钥只放在项目根目录的 `.env`，该文件已被 Git 忽略：

```dotenv
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
DEEPSEEK_TIMEOUT_SECONDS=30
DEEPSEEK_MAX_TOKENS=512
DEEPSEEK_DAILY_TOKEN_BUDGET=50000
DEEPSEEK_RUN_LOG_PATH=labs/sprint_01/runs.jsonl
```

启动最小 FastAPI 接口：

```bash
uv run uvicorn med_evidence_agent.api:app --reload
```

`POST /analyze` 请求体为 `{"topic": "公开医学检索主题"}`，响应是经过 Pydantic 校验的 `EvidenceQueryResult`。API 在真实请求前读取 UTC 当天成功记录的 `usage.total_tokens`；累计值达到 `DEEPSEEK_DAILY_TOKEN_BUDGET` 时返回 HTTP 429，且不会调用 DeepSeek。

服务启动后，运行固定的 5 主题真实验收：

```bash
uv run python labs/sprint_01/validate_public_topics.py
```

## 你会看到什么

终端会显示模型返回的 JSON，以及：

```json
{
  "request_id": "...",
  "latency_ms": 1234,
  "usage": {
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "total_tokens": 0
  }
}
```

每次运行还会追加一行到 `runs.jsonl`。这是本地调用账本：之后可以统计 Token、耗时与错误次数；它也已被 Git 忽略。

错误记录采用统一字段：

- `status_code`：HTTP 状态码，例如 401、429、500。
- `provider_error_code`：DeepSeek 响应中的业务错误码，例如 `invalid_api_key`。
- `response_error_code`：本地解析错误码，例如 `empty_content`、`schema_validation_failed`。
- `timeout_seconds`：发生超时时记录当次超时配置。
- `schema_name`：本次输出使用的数据合同，当前固定为 `EvidenceQuery`。

日志不会保存 API Key、Authorization 请求头或完整 Prompt。

## 验收

- 能成功得到 `research_topic`、`question_type` 和 `search_keywords` 三个字段。
- `EvidenceQuery` 拒绝空主题、非法 `question_type`、空关键词和额外字段。
- `evidence_query.schema.json` 能由代码重复生成。
- 输出中有 `usage` 与 `latency_ms`。
- `runs.jsonl` 新增一条 `status: success` 的记录。
- 离线 Demo 能看到 429、超时和 Schema 校验错误，不消耗真实 Token。
- [x] 使用环境变量临时覆盖为错误 Key，确认会记录 `http_error`，且不会泄漏密钥。
- [x] 达到 UTC 每日 Token 预算时，在外部请求前拒绝调用。
- [x] `POST /analyze` 能返回结构化结果，并将预算耗尽映射为 HTTP 429。
- [x] 输入明显的真实患者资料、个体化诊疗请求或公司资料时，不运行请求；改用公开、授权或模拟资料。
- [x] 5 个公开医学主题都能通过 `/analyze` 解析。

5 主题真实验收结果（2026-07-16）：

| 公开医学主题 | 解析类型 | 关键词数 | Total Tokens |
| --- | --- | ---: | ---: |
| 2 型糖尿病运动干预的公开临床指南 | `guideline_search` | 3 | 495 |
| 成人高血压限盐干预的公开系统综述与随机对照研究 | `paper_search` | 6 | 787 |
| 老年人流感疫苗有效性的公开随机对照研究 | `trial_search` | 5 | 692 |
| 阿尔茨海默病预防干预的公开临床试验登记 | `trial_search` | 4 | 549 |
| 哮喘吸入装置依从性的公开研究 | `paper_search` | 5 | 537 |

结果：5/5 通过，共消耗 3060 Token；每次响应都有 request ID、延迟、usage，并通过 `EvidenceQueryResult` 校验。

通过后，对实验产物执行第 1 周主项目提炼评审；可复用能力重构到 `src/med_evidence_agent/`，实验脚本改为调用主项目模块。

## 第 1 周主项目提炼评审

当前结论：**已完成。第 1 周可复用能力已迁入主项目，固定验收主题保留为学习样例。**

| 实验产物 | 评审结论 | 当前状态 |
| --- | --- | --- |
| 环境配置读取 | 迁入主项目 | 已迁入 `settings.py`，统一读取 `.env`、超时和 `max_tokens` |
| DeepSeek HTTP 调用 | 迁入主项目 | 已迁入 `deepseek_client.py`，支持注入 Mock Client |
| 每日 Token 预算 | 迁入主项目 | 已迁入 `analyzer.py`，按 UTC 当天账本在请求前检查 |
| FastAPI `/analyze` | 迁入主项目 | 已迁入 `api.py`，复用应用服务和 Pydantic 模型 |
| 结构化输出模型 | 迁入主项目 | 已迁入 `models.py`，JSON Schema 保留为实验产物 |
| 错误分类 | 迁入主项目 | 已迁入 `errors.py`，统一 HTTP、超时、网络和响应错误 |
| `runs.jsonl` 调用账本 | 迁入主项目接口、保留实验期本地文件 | 已迁入 `run_log.py`；本地日志继续忽略提交 |
| 固定公开医学问题 | 保留为学习样例 | 仅用于演示，不写入主项目业务逻辑 |
| 5 主题验收脚本 | 保留为学习样例 | 保留在 `validate_public_topics.py`，通过 HTTP 验收主项目接口，不迁入 `src/` |

第 1 周关闭清单：

- [x] 实验验收项全部通过。
- [x] 可复用代码进入 `src/med_evidence_agent/`。
- [x] `first_api_call.py` 改为调用主项目模块，不保留重复核心逻辑。
- [x] `tests/` 覆盖结构化输出、HTTP 错误、网络超时、空输出和非法 JSON。
- [x] `docs/project-status.md` 标记第 1 周验收完成并写明第 2 周唯一下一步。
- [x] 形成第 1 周收口 Git 提交。

以后每周都沿用这套规则：实验通过后必须做提炼评审；没有代码迁入时也要记录原因。

## 第 2 周学习进展

2026-07-20 已完成 DeepSeek Tool Calls、strict mode 和 `tool_choice` 官方资料阅读，并整理为 [第 2 周主题笔记](../../docs/learning-log/2026-07/2026-07-20-deepseek-tool-calls.md)。

代码阅读时优先使用 [第二周代码总结与调用链路](../../docs/learning-log/2026-07/2026-07-23-week-02-code-summary.md)：其中按真实执行顺序列出了文件职责、关键函数、完整链路和测试入口。

学习阶段先形成以下结论：

- Tool Calls 只让模型生成工具名和参数，真实工具必须由应用在校验后执行。
- 第一个实验只使用 `search_pubmed`，并通过指定函数 `tool_choice` 消除工具选择的不确定性。
- DeepSeek strict mode 是 Beta；所有对象属性必须必填并禁止额外字段，但不支持 Pydantic 当前会生成的字符串和数组长度关键字。
- strict mode 不能替代本地 Pydantic 参数校验、工具白名单、医疗数据边界、超时和错误处理。
- 不在本周提前实现多轮工具循环或思考模式上下文回传。

### 首个离线实验：`search_pubmed` 请求结构

2026-07-22 已完成首个单工具实验。运行：

```bash
uv run python labs/sprint_01/search_pubmed_tool_call_demo.py
```

脚本输出 strict 工具定义、指定函数 `tool_choice` 和通过本地 Pydantic 校验的参数，并明确显示 `network_request_sent: false`。它不会读取 API Key、调用 DeepSeek、访问 PubMed 或写入 `runs.jsonl`。

阶段验收：

- [x] `SearchPubMedArgs` 拒绝非法 JSON、空查询、`limit=0`、`limit=11`、缺字段和额外字段。
- [x] strict 传输 Schema 要求全部字段并禁止额外字段，不包含不受支持的字符串/数组长度关键字。
- [x] payload 只声明一个 `search_pubmed`，并通过指定函数 `tool_choice` 强制选择。
- [x] CLI 正常与非法输入均有自动测试，整个实验不发送网络请求。
- [x] 新增 18 个测试，全量回归为 43 passed；Ruff 和格式检查通过。

阶段性提炼结论：请求结构和参数校验迁入 `src/med_evidence_agent/tool_calling.py`，薄 CLI 保留为学习样例。当前没有实际搜索 handler，也没有把 Tool Calls 接入 `DeepSeekClient`。

### 第二个离线实验：最小工具注册表

2026-07-23 已完成只注册一个模拟 `search_pubmed` 的白名单注册表。运行：

```bash
# 正常分发
uv run python labs/sprint_01/tool_registry_demo.py --limit 1

# 非法参数：handler 不执行
uv run python labs/sprint_01/tool_registry_demo.py --limit 0

# 未知工具：白名单查找阶段拒绝
uv run python labs/sprint_01/tool_registry_demo.py --tool delete_database
```

阶段验收：

- [x] `ToolDefinition` 使用冻结 `dataclass` 保存名称、参数模型和异步 handler。
- [x] 合法参数经 Pydantic 规范化后正确分发到模拟 handler。
- [x] 非法参数不会调用 handler，返回稳定的 `invalid_tool_arguments`。
- [x] 未知工具不会触发动态导入或任意函数执行，返回稳定的 `unknown_tool`。
- [x] 模拟记录使用 `PMID-DEMO-*`，不冒充真实医学来源、不访问外部服务。
- [x] 新增 9 个测试，全量回归为 52 passed；Ruff 和格式检查通过。

阶段性提炼结论：`tool_registry.py` 和 `tool_errors.py` 迁入主项目；模拟 handler 与 CLI 保留在实验目录。当前仍未解析模型真实 `tool_calls`，也没有超时控制。

### 第二周离线 Demo 最终验收

在单工具注册表基础上加入另外两个工具合同、首个 Tool Call 响应解析和执行超时。运行全部固定场景：

```bash
uv run python labs/sprint_01/tool_registry_demo.py --scenario paper
uv run python labs/sprint_01/tool_registry_demo.py --scenario trial
uv run python labs/sprint_01/tool_registry_demo.py --scenario metadata
uv run python labs/sprint_01/tool_registry_demo.py --scenario invalid
uv run python labs/sprint_01/tool_registry_demo.py --scenario unknown
uv run python labs/sprint_01/tool_registry_demo.py --scenario timeout
```

最终验收：

- [x] 三个 strict 工具合同进入 `tool_choice="auto"` 离线请求结构。
- [x] 固定模拟模型响应能被解析为 `ToolCall`，并按名称分发到对应白名单工具。
- [x] 论文、试验登记和来源元数据三个成功场景选择正确。
- [x] 非法参数不执行 handler，未知名称不执行任何工具。
- [x] 慢 handler 超时后被取消并返回稳定 `tool_timeout`。
- [x] 六个场景均不发送网络请求，不读取 API Key，不写真实调用账本。
- [x] 全量 64 passed；Ruff、格式和 Diff 检查通过。

“正确选择”来自固定模拟模型响应，只验证离线协议链路，不作为真实 DeepSeek 选择准确率。当前只处理第一个 Tool Call，不实现工具结果回传或多轮循环。

### 真实单轮 Tool Call 验收

离线链路通过后，运行受每日预算保护的真实 DeepSeek Tool Call：

```bash
# 强制函数，先验证协议和 strict Schema
uv run python labs/sprint_01/real_single_tool_call.py --tool-choice search_pubmed

# 让模型在三个工具中自动选择
uv run python labs/sprint_01/real_single_tool_call.py --tool-choice auto
```

真实验收结果（2026-07-23）：

| 模式 | 返回工具 | 本地结果 | Latency | Total Tokens |
| --- | --- | --- | ---: | ---: |
| 指定函数 | `search_pubmed` | 模拟 handler 成功 | 1031 ms | 446 |
| `auto` | `search_pubmed` | 模拟 handler 成功 | 1290 ms | 706 |

- [x] 请求实际携带三个 strict 工具并访问 DeepSeek Beta `/chat/completions`。
- [x] 指定函数与 `auto` 都收到真实 `tool_calls` 并通过本地响应合同。
- [x] 模型 arguments 经对应 Pydantic 模型校验后才执行白名单 handler。
- [x] 两次成功共 1152 Token，安全账本不保存 arguments、Prompt、密钥或工具结果。
- [x] 工具结果没有回传 DeepSeek；当前仍是单轮验收。

真实兼容性结论：指定函数 `tool_choice` 需要显式关闭当前默认 thinking mode；真实 Tool Call 含可选 `index` 字段，本地模型已显式支持。受控环境运行真实命令时还需清除无效代理变量。

## 第 2 周主项目提炼评审

| 产物 | 评审结论 | 当前状态 |
| --- | --- | --- |
| 三工具参数模型、strict Schema、请求/响应合同 | 迁入主项目 | 已进入 `tool_calling.py` 并有测试 |
| 白名单注册表、错误和超时 | 迁入主项目 | 已进入 `tool_registry.py`、`tool_errors.py` 并有测试 |
| 三个模拟 handler | 保留为学习样例 | 留在 `mock_tool_handlers.py`，不冒充真实检索 |
| 六场景 CLI 和固定模拟模型响应 | 保留为学习样例 | 留在 `tool_registry_demo.py`，只做离线验收 |
| 真实单轮 Tool Call Client、预算和安全日志 | 迁入主项目 | 复用 `deepseek_client.py`、`analyzer.py`、`run_log.py` 并有 Mock 测试 |
| 真实单轮验收 CLI | 保留为学习样例 | 留在 `real_single_tool_call.py`，不实现结果回传 |
| 动态执行或任意 URL 工具 | 废弃/禁止 | 不使用 `eval`、动态导入或非白名单调用 |

第 2 周学习、实验验收、主项目提炼评审、文档更新和收口 Git 记录均已完成；可以开始第 3 周，但本 Sprint README 不提前实现第 3 周能力。

## 当前状态

- 已完成首次真实调用，并在本地留下 1 条 `success` 运行记录。
- 已实现 JSON 模式请求、request ID、延迟和 Token `usage` 记录。
- 已完成 Pydantic 输出校验、JSON Schema、超时/错误码归一化及 mock 自动化测试。
- 已完成每日 Token 预算保护、错误 Key 人工验收和最小 FastAPI `/analyze` 接口。
- 错误 Key 人工验收得到 HTTP 401；日志未包含本次伪造 Key，且不持久化上游错误消息。
- 5 个固定公开医学主题已通过真实 `/analyze` 解析，5/5 成功，共消耗 3060 Token。
- Ruff、格式检查和 69 个自动化测试全部通过；第 1、2 周均已关闭，Sprint 01 离线与真实单轮 Tool Call 验收已完成。
- 第 3 周知识范围已整理到 [完成第 3 周需要掌握的知识](../../docs/learning-log/2026-07/2026-07-26-week-03-agent-loop-theory.md)；后续实验属于 Sprint 02，不在本目录提前实现。
- 当前 Sprint 完整状态与下一步见 [`docs/project-status.md`](../../docs/project-status.md)。
