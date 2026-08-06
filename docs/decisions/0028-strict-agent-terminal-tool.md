# 0028：用 strict 终态工具完成 Agent 决策

- 状态：已接受
- 日期：2026-08-06

## 背景

正式 `/analyze` 原先让 DeepSeek 在需要检索时返回 Tool Call，在结束时以普通消息正文手写
`answer/clarify/refuse` JSON。真实 `deepseek-v4-pro` 能成功执行 PubMed Tool Call，但连续返回不符合终态
Pydantic 合同的正文；宽泛公开医学主题还可能在 `tool_choice=auto` 下返回多个并行调用，而有界 Agent Loop
明确要求每轮恰好一个工具。放宽解析或执行多个未知调用会削弱现有控制流、预算和来源边界。

DeepSeek 官方合同允许 `auto` 选择一个或多个工具，并支持 strict Function Schema；实际最小请求确认 Thinking
模式拒绝 `tool_choice=required`，非 Thinking 模式可以使用该值。

## 决定

- 保留四个可执行公开资料工具，新增只供模型提交终态的 strict `finalize_analysis`；它包含必填 `status`、
  `content` 和 `source_ids`，不会注册到 `ToolRegistry`，也不会增加工具执行计数；
- `DeepSeekAgentModel` 在单个 Tool Call 通过基础合同后识别 `finalize_analysis`，以 `TerminalPayload` 校验参数
  并转换为内部 `TerminalDecision`；非法参数返回稳定 `invalid_terminal_tool_payload`；
- 系统指令明确每轮必须且只能调用一个工具，需要更多资料时按轮串行调用，结束时只调用
  `finalize_analysis`；既有零个/多个 Tool Call 拒绝合同和来源交叉验证不变；
- Thinking 模式使用供应商支持的 `tool_choice=auto`，非 Thinking 模式使用 `tool_choice=required`；保留旧普通
  JSON 终态解析只用于向后兼容，不再作为正式请求的首选协议；
- 自动测试用 `MockTransport` 验证两种 `tool_choice`、终态 Schema、成功转换和非法参数；真实验收必须通过
  `scripts/demo.py --live` 执行 DeepSeek + PubMed，并得到带已观察来源的 `answer`。

## 影响

- 真实 Agent 终态由 strict Function Schema 约束，不再依赖模型在普通文本中稳定手写 JSON；
- `finalize_analysis` 是模型协议的一部分而不是外部副作用工具，Agent Loop 的可执行工具白名单、timeout、重复
  调用和工具计数语义保持不变；
- Thinking 的 `auto` 仍可能由供应商返回多个调用，应用继续 fail closed；明确的单调用指令已通过真实演示，但
  不能被表述为供应商级确定性保证；
- 本决策不增加自动重试、不保存模型原始响应、不放宽来源验证，也不改变最大三次模型决策和 Token 预算合同。
