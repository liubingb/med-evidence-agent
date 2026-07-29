# 当前架构

本文描述 `med-evidence-agent` 当前已经实现的结构，以及后续演进边界。它不是一次性设计稿，应随真实代码变化更新。

## 当前最小闭环

```text
CLI / FastAPI POST /analyze
   ↓
EvidenceAnalyzer → DailyTokenBudget → RunRecorder（读取 UTC 当日 usage）
   ↓ 预算可用
DeepSeekClient → DeepSeek API → EvidenceQuery（Pydantic 校验）
   ↓
EvidenceQueryResult → RunRecorder → labs/sprint_01/runs.jsonl
```

当前主项目是带本地预算保护的一次模型 API 调用，以及该能力的最小 HTTP 入口；尚未接入工具循环、检索、记忆、工作流或多 Agent 协作。Sprint 02 已开始用离线实验验证 Agent Loop，但尚未迁入 `src/`。

第 2 周另有一套尚未接入 DeepSeek 运行时的离线 Tool Calls 闭环：

```text
公开医学主题
   ↓
build_search_pubmed_tool_payload
   ↓
strict 工具定义 + 指定函数 tool_choice
   ↓
SearchPubMedArgs 本地 Pydantic 校验
   ↓
CLI 输出 payload（不发送网络请求、不执行工具）

三个 strict 工具定义 + tool_choice=auto 请求结构
   ↓
固定模拟模型 tool_calls 响应
   ↓
ToolCall Pydantic 响应校验
   ↓
ToolRegistry 精确匹配本地白名单名称
   ↓
对应 Pydantic 参数模型校验
   ↓
asyncio.wait_for 限制执行时间
   ↓
三个异步模拟 handler
   ↓
模拟公开记录 / 非法参数 / 未知工具 / 超时错误
```

这套闭环只验证单轮离线协议和本地执行安全：模型选择来自固定模拟响应，不代表真实模型选择准确率。该闭环没有真实 PubMed/ClinicalTrials 访问、真实 DeepSeek Tool Call、多工具并行执行、`role=tool` 回传或多轮 Agent Loop。

第 2 周收口时又接入了真实单轮模型选择：

```text
real_single_tool_call CLI
   ↓
DailyTokenBudget（读取同一本地 usage 账本）
   ↓
DeepSeekClient.select_tool
   ↓
DeepSeek Beta /chat/completions（三个 strict tools，thinking disabled）
   ↓
真实 ToolCall + request ID + latency + usage
   ↓
ToolRegistry 参数校验与限时执行
   ↓
本地模拟工具结果 → CLI 后停止
```

真实链路不会把工具结果作为 `role=tool` 消息回传模型，因此仍是单轮 Tool Call，不是 Agent Loop。

Sprint 02 Day 1-2 增加了一套尚未接入主项目的离线 Agent Loop 实验：

```text
公开医学主题
   ↓
ScriptedModel.decide(messages)（固定响应，不访问 DeepSeek）
   ↓
ToolCallDecision
   ↓
工具名 + Pydantic 规范化参数 → SHA-256 调用指纹
   ↓ 首次调用
ToolRegistry 校验并限时执行模拟 handler
   ↓
assistant(tool_calls) + tool(tool_call_id, result)
   ↓
ScriptedModel.decide(updated_messages)
   ├─ answer → 带模拟来源的终态
   ├─ 非法/未知/超时 → 安全 role=tool observation → clarify/refuse
   ├─ 相同调用 → repeated_tool_call，不再次执行
   └─ 第三次仍调用工具 → max_steps_exceeded，不执行该调用
```

step 日志只保存模型轮次、决策类型、状态、工具名和调用 ID，不保存 Prompt、arguments 或工具结果正文。

流式输出保持为独立离线实验：`stream_reader.py` 从固定 SSE 行中忽略空行和 keep-alive，分别聚合
`reasoning_content` 与 `content` delta，保存 `finish_reason` 和 usage，并要求以 `[DONE]` 正常结束。它尚未
接入 Agent Loop 或真实 HTTP Client。

真实异步模型 Client、FastAPI 接入和 15 条用例仍未实现。

## 代码职责

- `src/med_evidence_agent/settings.py`：项目级配置入口，读取密钥、模型、超时、单次输出上限、每日 Token 预算和账本路径。
- `src/med_evidence_agent/analyzer.py`：在结构化分析或真实 Tool Call 前检查 UTC 当日 Token 预算，并统一记录成功与错误。
- `src/med_evidence_agent/api.py`：最小 FastAPI `POST /analyze`，使用明确的请求/响应模型和安全错误映射。
- `src/med_evidence_agent/models.py`：`EvidenceQuery`、Token usage 和成功结果模型及 JSON Schema。
- `src/med_evidence_agent/deepseek_client.py`：支持 JSON Output 分析和真实单轮 strict Tool Call，请求后提取并校验模型响应。
- `src/med_evidence_agent/tool_calling.py`：三个 strict 工具合同、强制单工具或 `auto` 请求体、`ToolCall` 响应模型和首个调用提取；不执行网络请求。
- `src/med_evidence_agent/tool_registry.py`：用冻结 `dataclass` 保存工具定义与超时，按精确名称查找白名单，校验 JSON 参数后限时执行异步 handler。
- `src/med_evidence_agent/tool_errors.py`：无效 Tool Call、未知工具、非法参数和工具超时的稳定安全错误，不记录参数正文。
- `src/med_evidence_agent/errors.py`：HTTP、超时、网络和响应错误的统一分类。
- `src/med_evidence_agent/run_log.py`：不记录密钥、上游错误消息、完整 Prompt 或 Tool arguments 的本地 JSONL 记录器，并统计 UTC 每日 Token。
- `src/med_evidence_agent/__main__.py`：当前包启动与环境自检入口。
- `labs/sprint_01/first_api_call.py`：首次真实 API 调用实验，复用主项目模块。
- `labs/sprint_01/pydantic_schema_demo.py`：离线 Schema 生成和合法/非法输出校验。
- `labs/sprint_01/mock_error_demo.py`：离线 HTTP 429、超时和非法 JSON 演示。
- `labs/sprint_01/search_pubmed_tool_call_demo.py`：离线输出单工具请求体和已校验参数，明确标记未发送网络请求。
- `labs/sprint_01/mock_tool_handlers.py`：三个学习期异步模拟 handler 和注册表工厂，只返回自行编写的 `PMID-DEMO-*` / `NCT-DEMO-*` 记录。
- `labs/sprint_01/tool_registry_demo.py`：用固定模拟模型响应演示三类选择、非法参数、未知工具和超时；不访问外部服务。
- `labs/sprint_01/real_single_tool_call.py`：受预算保护地发送三个真实 Tool 定义，执行模型返回的第一个本地模拟工具，然后停止。
- `labs/sprint_01/runs.jsonl`：本地 JSON Lines 调用账本，已被 Git 忽略。
- `labs/sprint_02/agent_loop.py`：Day 1-2 离线实验，定义异步模型接口、脚本化 Fake Model、终态、重复指纹、安全 observation、step 日志和最多 3 次模型决策的 Loop。
- `labs/sprint_02/day_01_agent_loop_demo.py`：运行成功与重复调用两个固定场景，不读取密钥、不访问网络。
- `labs/sprint_02/day_02_agent_loop_demo.py`：运行非法参数、未知工具和 timeout 三个固定收敛场景。
- `labs/sprint_02/stream_reader.py`：离线聚合 SSE chunk/delta，并返回稳定流协议错误。
- `labs/sprint_02/day_02_stream_demo.py`：演示 content、reasoning、finish reason 和 usage 聚合。
- `tests/`：主项目自动化测试。

## 计划中的演进

```text
用户公开医学问题
   ↓
输入与安全校验
   ↓
问题结构化 / 检索规划
   ↓
公开资料工具（指南、论文、试验登记）
   ↓
来源白名单与证据提取
   ↓
证据综合 + 安全审查
   ↓
带引用回答 / 证据不足或医疗安全拒答
   ↓
脱敏 trace、usage、eval 与回归
```

这些模块按 Sprint 逐步加入；当前 Sprint 未要求的模块不提前搭建。

## 稳定边界

- 主语言：Python 3.12。
- 环境和依赖：`uv` + 根目录 `pyproject.toml`。
- 模型接入：通过配置选择模型，不在业务代码中写死 API Key。
- 数据：只允许公开、授权或模拟医学资料。
- 输出：证据整理而非医疗诊断；重要结论必须可追溯到来源。
- 测试：默认 mock 外部 API，只有明确的手工实验才调用真实服务。

## 何时更新本文

- 新增或拆分核心模块。
- 更改请求流程、状态流或持久化方式。
- 引入新的公开数据源、Agent 框架、RAG、MCP 或部署结构。
- 安全边界发生变化。
