# 第 12 周：persistence、checkpoint 与 human-in-the-loop

## 读到这里先懂这几个词

- **persistence（持久化）**：把内存中的流程状态保存到进程之外，使重启后仍能读取。
- **checkpoint（检查点）**：某个流程在某一时刻的 state 快照；它用于恢复，不等于业务数据库备份。
- **human-in-the-loop（人在回路中，HITL）**：流程在高风险动作前暂停，让人批准、编辑或拒绝后再继续。
- **interrupt**：代码主动暂停并等待外部决定；**thread_id** 用来找到需要恢复的同一条流程。

## 本周目标

完成一个可中断审批 Demo：

```text
生成候选动作
  -> 保存 checkpoint
  -> interrupt 等待人工决定
  -> approve / edit / reject
  -> 使用同一 thread_id 恢复
  -> 执行或终止
```

证明进程重启后能从持久 checkpoint 恢复，并保证未经批准的发布动作执行次数为 0。

## 一、先区分 persistence、checkpoint、store 与 trace

| 概念 | 保存什么 | 作用域 | 主要用途 |
| --- | --- | --- | --- |
| checkpoint | 某个 thread 的图状态快照 | 单线程/会话 | 恢复、中断、回放 |
| store | 应用定义的跨线程数据 | 自定义 namespace | 长期业务信息 |
| trace | 节点、模型、工具运行事件 | 一次或一组 run | 调试、评估、审计 |
| 业务数据库 | 来源、审批、发布记录 | 业务实体 | 事实与约束 |

checkpoint 不是业务数据库备份，trace 也不是恢复状态。需要跨线程共享的来源白名单属于业务配置或 store，不应复制到每个
thread 的全部 checkpoint。

## 二、thread 与 checkpoint

LangGraph checkpointer 按 `thread_id` 组织状态。恢复时必须使用同一个 thread ID；换一个 ID 就是新流程。

`thread_id` 应：

- 由服务端生成或验证；
- 稳定、不可与其他用户冲突；
- 不包含患者姓名、邮箱或问题正文；
- 与授权主体绑定，不能只靠用户提交字符串访问；
- 在日志中允许使用随机 ID 或不可逆摘要。

checkpoint 还应记录或关联：

- `checkpoint_id`；
- workflow/state schema version；
- 创建时间和最后更新时间；
- 当前节点/下一节点；
- run/request ID；
- 状态 checksum；
- 过期/保留策略。

## 三、选择 checkpointer

- `InMemorySaver/MemorySaver`：只适合离线实验；进程退出后丢失；
- SQLite saver：适合本地持久化实验；
- Postgres saver：适合需要并发和正式持久化的阶段；
- 生产环境需要异步运行时使用对应 async saver。

第 12 周的“重启恢复”不能只用内存 saver 验收。可以先用内存理解 API，但最终实验必须关闭进程后仍能读取 checkpoint。

## 四、interrupt 的真实恢复语义

当前 LangGraph 官方文档明确说明：

- `interrupt()` 需要 checkpointer 和 thread ID；
- payload 必须可 JSON 序列化；
- 恢复时把 `Command(resume=...)` 传给同一 thread；
- 恢复值会成为原 `interrupt()` 调用的返回值；
- **恢复时包含 interrupt 的节点会从节点开头重新执行**。

最后一点最重要：

```text
node start
  -> code before interrupt    # 恢复时会再次运行
  -> interrupt
  -> code after interrupt
```

因此 interrupt 之前只能做纯计算、读取或可安全重放的幂等操作。不能先发送、发布、写入不可逆记录，再请求审批。

## 五、审批状态机

审批不能只是布尔值：

```text
draft
  -> pending_review
      -> approved -> executing -> completed
      -> edited   -> pending_review（新版本重新审）
      -> rejected -> cancelled
      -> expired  -> cancelled
```

建议 approval record：

```json
{
  "approval_id": "approval-001",
  "thread_id": "thread-001",
  "action_type": "publish_evidence_summary",
  "action_version": 3,
  "payload_hash": "sha256:...",
  "decision": "approve",
  "reviewer_id": "reviewer-opaque-id",
  "decided_at": "2026-07-30T00:00:00Z",
  "reason_code": "source_review_passed",
  "consumed_at": null
}
```

审批绑定 action version 和 payload hash。编辑后 payload 改变，旧审批立即失效，必须重新审核。

## 六、approve / edit / reject

### approve

- 只批准 interrupt 展示的精确版本；
- 执行前再次核对 payload hash、来源状态和审批未过期；
- 审批只消费一次；
- 执行仍需要幂等键。

### edit

- 编辑值必须重新通过 Pydantic、来源白名单和医疗安全校验；
- 保存旧版与新版的最小 diff/版本，不覆盖历史 checkpoint；
- 重大编辑回到 `pending_review`；
- 不允许编辑注入新的任意工具名或来源。

### reject

- 记录稳定 reason code 和可选脱敏说明；
- 不执行待审批工具；
- 清晰进入 cancelled/refused 终态；
- 重新提交必须创建新 action version，不能复用旧 approval。

## 七、来源审核在本项目中的位置

```text
retrieve allowed sources
  -> synthesize draft with citations
  -> deterministic source/citation validation
  -> interrupt:
       展示 source IDs、标题、许可、日期、claim 映射和 payload hash
  -> reviewer approve/edit/reject
  -> final safety revalidation
  -> publish/return
```

人工审批不是让审核者看到隐藏的私密来源；进入审批前仍要完成来源白名单和许可过滤。

## 八、状态更新与 time travel

官方 persistence 文档说明，`update_state` 会创建新 checkpoint，而不是原地改旧 checkpoint；有 reducer 的字段仍按 reducer
规则更新。

学习时要区分：

- resume：继续当前 interrupt；
- update state：基于旧状态生成新 checkpoint；
- replay/time travel：从历史 checkpoint 重新执行后续节点；
- fork：从旧 checkpoint 走另一条分支。

replay 可能再次执行 LLM/API/interrupt，所以不能把“有 checkpoint”误解为“所有外部调用自动只执行一次”。

## 九、安全与保留策略

- checkpoint serializer 不启用不受信任 pickle；
- state 只含公开/模拟资料的稳定 ID 与必要摘要；
- approval payload 不保存密钥或完整外部响应；
- reviewer 身份由认证层提供，不接受模型声明；
- thread/checkpoint 读取需要授权检查；
- 定义过期、删除和最大 checkpoint 数；
- 日志记录访问失败，不泄露 checkpoint 内容；
- schema/version 迁移失败时 fail closed。

## 十、故障实验

至少覆盖：

1. interrupt 后正常 approve；
2. interrupt 后 edit，再次验证并重新审批；
3. interrupt 后 reject，副作用次数为 0；
4. interrupt 后进程退出，重启后同 thread 恢复；
5. 使用错误 thread ID 不能恢复；
6. 重复发送同一 resume 请求只消费一次审批；
7. payload hash 不匹配时拒绝执行；
8. checkpoint 损坏或 schema version 不支持时安全失败；
9. 审批过期后拒绝执行；
10. 非授权 reviewer 无法读取/决定。

## 十一、本周验收标准

- 使用持久 checkpointer 完成重启恢复；
- approve/edit/reject 三条状态路径可演示；
- 未审批、拒绝、过期和 hash 不匹配时副作用为 0；
- interrupt 前无非幂等写操作；
- approval 绑定 action version 与 payload hash；
- checkpoint state 可序列化、可版本化且不含敏感正文；
- 重复 resume 不重复执行；
- 完成第 12 周提炼评审后再决定持久化接口是否迁入主项目。

## 常见坑

- 用 InMemorySaver 宣称“重启后可恢复”；
- 把 `thread_id` 当成授权凭证；
- 在 interrupt 前先执行外部写操作；
- 编辑内容后沿用旧审批；
- 一个 `approved=true` 永久放行所有后续动作；
- replay 时重复发送或发布；
- checkpoint 保存整个 HTTP client 或完整模型响应；
- 使用 pickle 反序列化不可信数据；
- 人工审批替代自动来源/安全校验。

## 自测题

1. checkpointer、store、trace 和业务数据库分别负责什么？
2. 为什么 interrupt 前的副作用必须幂等？
3. 为什么 edit 后需要新 action version 和重新审批？
4. thread ID 为什么不能单独作为授权凭证？
5. resume、replay 和 update_state 的语义有什么不同？
6. 如何证明重复 resume 不会重复发布？

## 官方资料

- [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph Memory](https://docs.langchain.com/oss/python/langgraph/add-memory)
- [LangGraph Checkpointer integrations](https://docs.langchain.com/oss/python/integrations/checkpointers)
