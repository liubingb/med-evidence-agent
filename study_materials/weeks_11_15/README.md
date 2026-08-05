# 第 11-15 周状态持久化与可靠性学习总结

整理日期：2026-07-30

本阶段会在 state、checkpoint、timeout、retry 和幂等第一次承担作用时就地解释。忘记 Agent Loop 等前置概念时
可查上一级的[基础概念与术语索引](../00_foundations_and_glossary.md)，不用先背完整术语表。

这组资料承接第 6-10 周已经规划的 RAG、引用和评估能力，目标是把一次性 Agent 调用升级为可恢复、可中断、
可审批、可重放且不会重复产生副作用的流程。资料只用于后续阶段预习，不代表 LangGraph、Agents SDK、持久化或
v0.3 已经接入主项目。

框架 API 更新较快。本文依据 2026-07-30 的官方资料整理；到实际 Sprint 时必须重新核对文档、固定依赖版本，
不能直接复制这里的 API 片段后跳过兼容性实验。

## 五周主线

```text
第 11 周：把隐含在代码里的流程显式建模为 state + nodes + edges
  ↓
第 12 周：用 checkpoint 保存线程状态，在关键动作前 interrupt 并等待审批
  ↓
第 13 周：让重试、恢复、取消和重复请求不产生重复副作用
  ↓
第 14 周：用故障注入比较自建 Loop、Agents SDK 与 LangGraph
  ↓
第 15 周：不再加框架，组合 RAG + Tools + 状态图并完成 v0.3 收口
```

| 周次 | 核心问题 | 最小产物 | 本周不做 |
| --- | --- | --- | --- |
| 第 11 周 | 业务状态和控制流怎样显式、可序列化、可测试？ | `validate -> route -> success/reject` 状态图、Mermaid、节点 trace | persistence、审批 UI |
| 第 12 周 | 进程重启后如何恢复到同一线程，并由人批准精确版本？ | checkpoint + approve/edit/reject Demo | 自动重试所有失败 |
| 第 13 周 | 恢复或重试时怎样避免重复发布、重复写入？ | 幂等执行器、retry budget、取消与补偿实验 | 新 Agent 框架 |
| 第 14 周 | 框架是否真的降低复杂度或提高可靠性？ | Agents SDK + DeepSeek 兼容/故障注入对比 | 默认替换现有实现 |
| 第 15 周 | 所有能力组合后能否经受断网、超时、重启和拒绝审批？ | 集成矩阵、失败 trace、ADR、v0.3 报告 | 学习新框架 |

## 推荐阅读顺序

1. [第 11 周：LangGraph 状态图与可序列化 state](week_11_langgraph_state.md)
2. [第 12 周：persistence、checkpoint 与 human-in-the-loop](week_12_persistence_hitl.md)
3. [第 13 周：durable execution、幂等、重试、取消与 memory 边界](week_13_durable_reliability.md)
4. [第 14 周：OpenAI Agents SDK、DeepSeek 适配与框架比较](week_14_agents_sdk_comparison.md)
5. [第 15 周：RAG + Tools + 状态图故障注入与 v0.3 收口](week_15_integration.md)

## 贯穿五周的固定原则

- checkpoint 只能保存流程状态，不能自动撤销或去重数据库、HTTP 和文件系统的外部副作用。
- “恢复”通常意味着某些代码会再次执行；所有写操作都要有幂等键、状态核对或补偿策略。
- 审批必须绑定具体 action、参数摘要、版本和审批人，不能只保存一个可永久复用的 `approved=true`。
- retry 只处理明确的瞬时故障，并受最大次数、总耗时、退避和 jitter 约束。
- timeout 会触发取消，但取消本地任务不保证远端动作没有成功；不确定状态必须先 reconciliation。
- state、checkpoint、长期 store、Prompt 上下文和业务数据库是不同边界，不能混为“memory”。
- guardrail 是额外防线，不替代 Pydantic 校验、工具白名单、来源过滤、审批和医疗安全边界。
- trace/checkpoint 默认不得保存患者资料、公司资料、密钥、完整 Prompt、工具参数或结果正文。
- 框架比较以状态数、重复代码、失败恢复、可测试性、P95 和维护成本为依据，不以 Demo 代码行数决定。

## 最终应能讲清楚

- 状态图相比普通 `for/while` 循环增加了什么能力，又引入了什么成本；
- checkpoint、thread、store、trace、业务记录分别保存什么；
- 为什么 interrupt 恢复可能重新执行节点开头，以及这对副作用意味着什么；
- 幂等键、重试预算、取消、补偿和 reconciliation 如何配合；
- Agents SDK 的 Agent/Runner/tools/guardrails 与 LangGraph 的职责边界；
- 为什么兼容 OpenAI Chat Completions 不等于兼容 Agents SDK 的全部能力；
- 第 15 周如何用故障注入和 ADR 决定最终保留哪些框架能力。
