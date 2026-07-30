# 第 11-15 周状态持久化与可靠性资料学习总结

日期：2026-07-30

## 总结

第 11-15 周的主线不是“学习两个 Agent 框架”，而是逐步回答一个可靠性问题：

```text
流程状态如何显式表达
  -> 如何保存和恢复
  -> 如何安全重放而不重复副作用
  -> 框架是否真正降低这些复杂度
  -> 组合后能否通过故障注入
```

详细讲义：

- [第 11-15 周总览](../../../study_materials/weeks_11_15/README.md)
- [第 11 周：LangGraph 状态图](../../../study_materials/weeks_11_15/week_11_langgraph_state.md)
- [第 12 周：persistence、checkpoint 与 HITL](../../../study_materials/weeks_11_15/week_12_persistence_hitl.md)
- [第 13 周：durable execution 与可靠性](../../../study_materials/weeks_11_15/week_13_durable_reliability.md)
- [第 14 周：Agents SDK 与框架比较](../../../study_materials/weeks_11_15/week_14_agents_sdk_comparison.md)
- [第 15 周：集成、故障注入与 v0.3](../../../study_materials/weeks_11_15/week_15_integration.md)

## 每周核心结论

### 第 11 周

- LangGraph 的核心是 State、Nodes 和 Edges；价值在于显式状态与控制流，不是装饰普通函数。
- state 只保存恢复所需的可序列化事实和稳定 ID，不保存 client、Task、密钥或无限正文。
- reducer 决定状态更新的合并方式，配置错误会在并行和 replay 时制造重复。
- 简单、短、无恢复需求的工具 Loop 仍可能继续使用自建实现。

### 第 12 周

- checkpointer 保存单一 thread 的图状态；store、trace 和业务数据库承担不同责任。
- interrupt 恢复时节点会从开头重新执行，所以 interrupt 前不能放非幂等副作用。
- approve/edit/reject 必须绑定 action version 和 payload hash；编辑后旧审批失效。
- thread ID 是恢复指针，不是授权凭证；生产恢复实验不能只使用内存 saver。

### 第 13 周

- checkpoint 不会自动让写操作幂等；恢复和 retry 之前必须判断副作用是否已发生。
- idempotency key 代表业务意图，同 key 不同 payload 必须冲突。
- retry 只处理瞬时故障，并受次数、总耗时、backoff、jitter、Token/成本和 workflow deadline 约束。
- `CancelledError` 清理后通常要继续传播；本地取消不保证远端动作未成功，结果不确定时先 reconciliation。
- graph state、checkpoint、store 和模型上下文分别裁剪，不能把全部历史重新塞回 Prompt。

### 第 14 周

- Agents SDK 可减少 Agent/Runner/function-tool/guardrail 样板，但不替代业务幂等、来源过滤和持久化责任。
- DeepSeek 可通过 OpenAI-compatible Chat Completions 路径做最小适配，但 tools、strict、stream、usage 和错误合同必须逐项验证。
- input guardrail 只覆盖首个 Agent，output guardrail 只覆盖最终 Agent，tool guardrail 也不覆盖所有工具类型。
- Agents SDK tracing 默认开启且可能记录模型/工具输入输出；本项目实验必须关闭敏感数据采集或整个 tracing。
- 是否迁入必须通过故障注入和量化比较决定。

### 第 15 周

- 不再学习新框架，组合 RAG、Tools、状态图、审批、幂等、取消和恢复。
- 断网、timeout、重复请求、重启、审批编辑/拒绝、来源撤回和取消都是必测场景。
- 每条失败 trace 固化为回归 fixture；框架取舍写入 ADR。
- 全量验收、文档和 Git 提交完成后才能打 v0.3。

## 五个容易混淆的边界

| 容易混淆 | 正确认识 |
| --- | --- |
| checkpoint = 业务数据库 | checkpoint 只保存流程快照，业务事实仍有独立约束 |
| resume = 从 interrupt 下一行继续 | 当前语义会从包含 interrupt 的节点开头重新执行 |
| timeout = 远端失败 | timeout 只说明本地没有按时得到结果 |
| guardrail = 完整安全系统 | guardrail 只是分层防线之一，且覆盖范围有限 |
| OpenAI compatible = SDK 全功能兼容 | 只代表部分 API 形状相似，功能必须逐项验证 |

## 对主项目的约束

- 当前真实进度仍是第 3 周 Day 1-2，不能因为预习完成而跳过第 3-10 周实验和提炼评审。
- 第 11 周先做离线小图；第 12 周再加入持久化和审批；第 13 周才处理可靠副作用。
- 第 14 周 Agents SDK 只做 adapter/故障注入实验，不默认替换现有 Loop。
- 第 15 周根据证据只保留一套清晰的正式编排路径，避免长期维护三套实现。
- 全程只使用公开、授权或模拟资料，不保存患者信息、公司资料或私密账号数据。

