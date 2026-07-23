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

当前阶段是带本地预算保护的一次模型 API 调用，以及该能力的最小 HTTP 入口；不是完整 Agent：没有工具循环、检索、记忆、工作流或多 Agent 协作。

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

这套闭环只验证单轮离线协议和本地执行安全：模型选择来自固定模拟响应，不代表真实模型选择准确率。当前仍没有真实 PubMed/ClinicalTrials 访问、真实 DeepSeek Tool Call、多工具并行执行、`role=tool` 回传或多轮 Agent Loop。

## 代码职责

- `src/med_evidence_agent/settings.py`：项目级配置入口，读取密钥、模型、超时、单次输出上限、每日 Token 预算和账本路径。
- `src/med_evidence_agent/analyzer.py`：在请求前检查 UTC 当日 Token 预算，并统一记录成功与错误。
- `src/med_evidence_agent/api.py`：最小 FastAPI `POST /analyze`，使用明确的请求/响应模型和安全错误映射。
- `src/med_evidence_agent/models.py`：`EvidenceQuery`、Token usage 和成功结果模型及 JSON Schema。
- `src/med_evidence_agent/deepseek_client.py`：DeepSeek 请求、响应提取和 Pydantic 校验。
- `src/med_evidence_agent/tool_calling.py`：三个 strict 工具合同、强制单工具或 `auto` 请求体、`ToolCall` 响应模型和首个调用提取；不执行网络请求。
- `src/med_evidence_agent/tool_registry.py`：用冻结 `dataclass` 保存工具定义与超时，按精确名称查找白名单，校验 JSON 参数后限时执行异步 handler。
- `src/med_evidence_agent/tool_errors.py`：无效 Tool Call、未知工具、非法参数和工具超时的稳定安全错误，不记录参数正文。
- `src/med_evidence_agent/errors.py`：HTTP、超时、网络和响应错误的统一分类。
- `src/med_evidence_agent/run_log.py`：不记录密钥、上游错误消息和完整 Prompt 的本地 JSONL 记录器，并统计 UTC 每日 Token。
- `src/med_evidence_agent/__main__.py`：当前包启动与环境自检入口。
- `labs/sprint_01/first_api_call.py`：首次真实 API 调用实验，复用主项目模块。
- `labs/sprint_01/pydantic_schema_demo.py`：离线 Schema 生成和合法/非法输出校验。
- `labs/sprint_01/mock_error_demo.py`：离线 HTTP 429、超时和非法 JSON 演示。
- `labs/sprint_01/search_pubmed_tool_call_demo.py`：离线输出单工具请求体和已校验参数，明确标记未发送网络请求。
- `labs/sprint_01/mock_tool_handlers.py`：三个学习期异步模拟 handler 和注册表工厂，只返回自行编写的 `PMID-DEMO-*` / `NCT-DEMO-*` 记录。
- `labs/sprint_01/tool_registry_demo.py`：用固定模拟模型响应演示三类选择、非法参数、未知工具和超时；不访问外部服务。
- `labs/sprint_01/runs.jsonl`：本地 JSON Lines 调用账本，已被 Git 忽略。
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
