# Sprint 02 - 异步 Agent Loop 与回归测试

Sprint 02 覆盖第 3-4 周。第 3 周先用离线 Fake Model 和模拟工具证明一个有界 Agent Loop 可以安全收敛，
再接入主项目；第 4 周集中补 FastAPI testing、fixture、mock 和异常回放。

## 当前唯一目标：第 3 周 Day 1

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
uv run pytest tests/test_agent_loop.py tests/test_agent_loop_demo.py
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
- [ ] 失败、未知工具、非法参数和 timeout observation 留到 Day 2。
- [ ] 流式 chunk/delta 聚合留到 Day 2 独立实验。
- [ ] 主项目接入和 15 条用例尚未开始。

## 阶段性提炼结论

Day 1 代码暂时保留在 `labs/sprint_02/`，作为状态和消息合同实验；本周最小实验全部通过后，再评审哪些类型、
循环控制和错误合同应迁入 `src/med_evidence_agent/`。当前不在主项目保留第二套正式实现。
