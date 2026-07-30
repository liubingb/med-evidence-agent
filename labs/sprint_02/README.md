# Sprint 02 - 异步 Agent Loop 与回归测试

Sprint 02 覆盖第 3-4 周。第 3 周先用离线 Fake Model 和模拟工具证明一个有界 Agent Loop 可以安全收敛，
再接入主项目；第 4 周集中补 FastAPI testing、fixture、mock 和异常回放。

## 当前状态：第 3 周核心代码与 15 条主项目集成用例完成

Day 1 建立成功、重复调用和最大步数路径；Day 2 将非法参数、未知工具和 timeout 转换为安全
`role=tool` observation，并增加不记录 Prompt、arguments 或结果正文的 step 日志。之后已完成主项目提炼与
真实异步模型接入；流式输出继续作为独立离线 SSE 聚合实验，不与首个 Agent Loop 混合。

第 4-6 周的[集中预习资料](../../study_materials/weeks_04_06/README.md)已经整理，但只用于提前学习，不计入
Sprint 02 或后续 Sprint 的代码进度与验收。主项目集成用例现已关闭；后续按
[20 天面试 MVP 计划](../../docs/interview-mvp-plan.md)推进真实数据、RAG、eval 和工程化。
第 7-10 周的[RAG 可靠性学习总结](../../study_materials/weeks_07_10/README.md)也已完成，不改变当前真实进度。
第 11-15 周的[状态持久化与可靠性学习总结](../../study_materials/weeks_11_15/README.md)也已完成，仍不代表后续
Sprint 的代码或验收已经开始。
第 16-20 周的[生产化、评估、安全与 MCP 学习总结](../../study_materials/weeks_16_20/README.md)也已完成；当前不提前
接入 CI eval、OpenTelemetry 或 MCP。
第 21-24 周的[作品集、部署与面试表达学习总结](../../study_materials/weeks_21_24/README.md)也已完成；这只是最终阶段
预习，不代表 README 重构、配套工具打包、部署或 v1.0 已开始。
基于当前真实代码证据整理的[AI Agent 面试专稿](../../study_materials/interview/README.md)也已完成；这项文档工作
不改变 Sprint 02 状态。

## Day 1 目标

实现离线、非流式、最多 3 次模型决策的最小异步 Agent Loop，先验收：

- 成功场景：模型请求一次 `search_pubmed`，应用执行模拟工具，模型第二次返回带模拟来源的 `answer`；
- 重复场景：模型第二次以不同 JSON 字段顺序请求相同工具和参数，应用在 handler 前识别并停止；
- 步数边界：第三次模型决策仍返回新 Tool Call 时不执行该工具，返回 `max_steps_exceeded`。

本阶段不调用 DeepSeek、不访问 PubMed、不实现流式解析、不修改 FastAPI，也不提前实现第 3 周全部错误恢复和
15 条集成用例。

## 运行

```bash
uv run python -m labs.sprint_02.day_01_agent_loop_demo --scenario success
uv run python -m labs.sprint_02.day_01_agent_loop_demo --scenario repeat
uv run python -m labs.sprint_02.day_02_agent_loop_demo --scenario invalid
uv run python -m labs.sprint_02.day_02_agent_loop_demo --scenario unknown
uv run python -m labs.sprint_02.day_02_agent_loop_demo --scenario timeout
uv run python -m labs.sprint_02.day_02_stream_demo
uv run pytest tests/test_agent_loop.py tests/test_agent_loop_demo.py
uv run pytest tests/test_agent_loop_errors.py tests/test_stream_reader.py tests/test_day_02_demos.py
```

两个 CLI 场景都使用固定响应的 `ScriptedModel` 和自行编写的 `PMID-DEMO-*` 模拟来源，输出包含
`network_request_sent: false`。

## Day 1 调用链

```text
公开医学主题
  -> ScriptedModel.decide(messages)
  -> ToolCallDecision
  -> 规范化参数并计算调用指纹
  -> ToolRegistry 校验参数并限时执行模拟 handler
  -> role=tool + 原 tool_call_id
  -> ScriptedModel.decide(updated_messages)
  -> answer 或 repeated_tool_call
```

## Day 1 验收

- [x] Fake Model 使用异步 `decide()`，不会访问真实模型。
- [x] Loop 使用 `for` 和 `max_model_turns=3`，没有无界 `while True`。
- [x] 成功场景按 `user -> assistant(tool_calls) -> tool -> assistant` 顺序保存消息。
- [x] `role=tool` 使用对应 Tool Call 的原始 ID。
- [x] `answer` 必须包含至少一个模拟来源 ID。
- [x] 相同工具与规范化参数只执行一次，原始 JSON 字段顺序不影响重复检测。
- [x] 第三次模型决策仍请求工具时不执行该工具。
- [x] CLI 不读取 API Key、不发送网络请求。
- [x] 失败、未知工具、非法参数和 timeout observation 已在 Day 2 完成。
- [x] 流式 chunk/delta 聚合已在 Day 2 独立实验完成。
- [x] Loop 正式实现已迁入主项目，实验改为复用正式模块。
- [x] 15 条主项目集成用例覆盖正常、异常、安全和脱敏 trace 回放。

## Day 2 调用链

```text
ToolCallDecision
  -> 工具名和参数校验
  ├─ 非法参数 -> invalid_tool_arguments observation
  ├─ 未知工具 -> unknown_tool observation
  └─ handler 超时并取消 -> tool_timeout observation
  -> role=tool + 原 tool_call_id
  -> ScriptedModel.decide(updated_messages)
  -> clarify 或 refuse

固定 SSE 行
  -> 忽略空行和 keep-alive
  -> 逐个解析 chunk
  -> 分别聚合 reasoning_content 和 content delta
  -> 保存 finish_reason 与 usage
  -> [DONE] 后生成 StreamResult
```

## Day 2 验收

- [x] 非法参数与未知工具在 handler 前被拒绝，执行次数为 0。
- [x] timeout handler 被取消，错误正文和参数不进入 observation。
- [x] 三类错误均使用原 `tool_call_id` 写回安全 `role=tool` 消息。
- [x] 下一次 Fake Model 决策在第 2 步进入 `clarify` 或 `refuse`。
- [x] step 日志只保存模型轮次、决策类型、状态、工具名和调用 ID。
- [x] SSE 聚合器忽略 keep-alive，聚合 content/reasoning/usage，并要求 `[DONE]`。
- [x] 损坏 JSON、非法 delta 和缺少 `[DONE]` 返回稳定 `stream_error`。
- [x] 两组 Day 2 CLI 不读取 API Key、不访问网络。
- [x] Ruff、格式和全量 100 tests 通过。
- [x] 真实异步 DeepSeek 模型适配与主项目接入完成。
- [x] 15 条主项目集成用例全部通过。

## 第 3 周主项目提炼结论

| 分类 | 结论 |
| --- | --- |
| 迁入主项目 | 有界 Loop、终态合同、重复指纹、错误 observation、来源校验、step 日志、异步 DeepSeek 适配、逐轮预算与 FastAPI 接入 |
| 保留为学习样例 | `ScriptedModel`、固定场景 CLI、模拟 handler、固定 SSE 聚合器 |
| 暂不迁入 | 流式 SSE 聚合；本周不与 Tool Calls Loop 混合 |
| 废弃/重做 | 实验目录中的重复 Loop 实现；现已改为直接导入正式模块 |

正式调用链：

```text
POST /analyze
  -> AgentAnalyzer
  -> RecordedDecisionModel（逐轮预算和安全记录）
  -> DeepSeekAgentModel（httpx.AsyncClient）
  -> AgentLoop（最多 3 次决策）
  -> ToolRegistry 参数校验与 timeout
  -> role=tool observation
  -> answer / clarify / refuse
```

`answer` 的来源必须出现在先前可信工具 observation 中，否则应用返回 `refuse`。主项目目前只注册工具合同；
真实 PubMed/ClinicalTrials 后端尚未实现时返回 `tool_unavailable`，不会把实验模拟记录当成真实证据。

新增 `tests/test_agent_integration.py`，以脚本化模型、正式 `AgentAnalyzer`、正式 `ToolRegistry`、FastAPI
dependency override 和临时运行账本完成 15 条离线集成验收。全量 100 项测试通过；正式 Git 提交仍待形成。
