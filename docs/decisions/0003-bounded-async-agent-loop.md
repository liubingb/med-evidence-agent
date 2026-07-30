# 0003：采用自建有界异步 Agent Loop

状态：已采用
日期：2026-07-30

## 背景

第 3 周需要把单轮 Tool Call 扩展为 `model -> tool -> observation -> model`，同时保证医疗资料输出有来源、
工具参数经过校验、慢调用可取消、重复副作用和死循环为 0。当前范围不要求 LangGraph、Agents SDK、真实
PubMed/ClinicalTrials 数据源或流式 Tool Calls。

## 决定

- 在 `src/med_evidence_agent/` 保留一个不依赖大型框架的异步 Agent Loop。
- 一步定义为一次模型决策，最多 3 步；第三步 Tool Call 不执行。
- 每轮只接受一个 Tool Call，所有名称和参数都经本地注册表与 Pydantic 校验。
- 用规范化参数指纹阻止重复执行，用工具 timeout 触发取消。
- `answer` 的来源 ID 必须来自此前可信工具 observation，否则改为 `refuse`。
- 使用 `httpx.AsyncClient` 调用 DeepSeek，并在每次模型决策前检查预算、调用后记录 usage。
- 正式日志不保存完整 Prompt、消息历史、arguments、工具结果正文或 `reasoning_content`。
- Fake Model、固定 SSE 和模拟数据只留在实验目录；真实数据源未实现前正式 handler 返回
  `tool_unavailable`。

## 影响

- FastAPI `POST /analyze` 进入异步 Agent Loop；旧的单轮结构化能力保留为 `POST /structure`。
- 当前默认 Agent 可以安全收敛到 `clarify/refuse`，但在真实公开数据源接入前不能发布带证据的真实答案。
- 非流式 Loop 保持小而可审计；流式 Tool Calls、并行工具、框架迁移和持久状态留给后续明确 Sprint。
- 第 3 周仍需 15 条主项目集成用例才能按仓库规则正式收口。
