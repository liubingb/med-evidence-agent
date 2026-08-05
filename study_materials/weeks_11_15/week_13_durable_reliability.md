# 第 13 周：durable execution、幂等、重试、取消与 memory 边界

## 读到这里先懂这几个词

- **durable execution（可恢复执行）**：流程中断后可从已保存状态继续，而不是只能从头再跑。
- **幂等**：同一业务意图重复执行，最终不会多产生一次发布、写入或扣费等副作用。
- **retry（重试）**：对明确的瞬时失败再次尝试，并受次数、总耗时和退避预算限制。
- **cancellation（取消）**：请求本地任务停止；它不保证已经发到远端的动作没有成功。
- **reconciliation（状态核对）**：结果不确定时先查询远端真实状态，再决定继续、补偿还是结束。

## 本周目标

完成一个幂等任务执行器实验：

- 相同意图并发或重复提交，只产生一次外部副作用；
- 瞬时失败按 retry budget 重试；
- 永久失败不重试；
- timeout 后传播取消并执行清理；
- 远端结果不确定时先 reconciliation；
- 失败后可从 checkpoint 恢复；
- 至少回放 3 个失败 trace。

## 一、durable execution 不等于自动可靠

checkpoint 可以让流程从已保存状态继续，但可靠性仍取决于：

- 节点重放是否确定；
- 外部副作用是否幂等；
- retry 是否有限且只针对可重试错误；
- timeout/cancel 是否正确传播；
- 半完成操作如何核对或补偿；
- state/schema/model/tool 版本是否可恢复；
- 长上下文是否受控。

框架只能提供机制，不能替业务定义“什么算同一意图”和“怎样撤销发布”。

## 二、幂等

### 1. 定义

同一业务意图执行一次或多次，最终产生相同的业务效果，不增加额外副作用。

例如：

- 重复读取公开来源天然接近幂等；
- 重复写相同状态可能幂等；
- 发送、发布、扣费、追加记录通常不是天然幂等；
- “函数返回一样”不代表外部效果幂等。

### 2. idempotency key

key 应代表业务意图，而不是每次网络尝试：

```text
tenant/user scope
  + operation type
  + stable action ID/version
  + normalized payload hash
```

同一 key + 不同 payload 必须返回冲突，不能静默复用旧结果。不同业务意图也不能只因为参数相似而共用 key。

### 3. 状态记录

```text
new
  -> in_progress
  -> succeeded
  -> failed_retryable
  -> failed_permanent
  -> outcome_unknown
  -> compensated
```

服务端应原子记录 key、payload hash 和结果状态。只在内存 set 中去重无法跨进程重启或多 worker 生效。

### 4. “效果一次”而非轻率声称 exactly-once

网络可能出现：

```text
远端动作成功
  -> 响应在网络中丢失
  -> 本地看到 timeout
```

此时直接重试可能重复副作用。本项目应追求：

- 幂等 token；
- 可查询远端状态；
- 本地 intent/outcome 记录；
- 不确定时 reconciliation；
- 必要时人工处理。

不要仅凭“发送函数被调用一次”宣称分布式 exactly-once。

## 三、retry budget

### 1. 只重试瞬时错误

可考虑重试：

- 连接重置；
- 明确的 timeout；
- 429/部分 5xx；
- 上游明确返回稍后重试。

通常不重试：

- Pydantic/Schema 校验失败；
- 未知工具；
- 401/403；
- 医疗安全拒答；
- 来源许可不允许；
- 审批拒绝；
- 不支持的模型能力。

### 2. budget 不只是次数

同时限制：

- 最大 attempts（包含首次）；
- 总 elapsed time；
- 单次 timeout；
- 最大退避间隔；
- 单请求 Token/成本；
- 整个 workflow 的累计调用数；
- 上游 `Retry-After`；
- 并发重试数量。

### 3. backoff 与 jitter

指数退避减少连续冲击，jitter 避免大量任务在相同时间再次请求。没有 jitter 的相同重试计划可能形成“惊群”。

retry policy 应写进 trace：

```json
{
  "attempt": 2,
  "max_attempts": 3,
  "error_type": "upstream_timeout",
  "retryable": true,
  "delay_ms": 842,
  "elapsed_budget_ms": 2400
}
```

不记录上游错误正文、Prompt、参数或密钥。

## 四、timeout 与 cancellation

### 1. timeout 是预算，不是完成保证

要区分：

- connect timeout；
- read timeout；
- tool/node attempt timeout；
- idle timeout；
- workflow deadline；
- 人工审批等待（通常不是普通网络 timeout）。

外层 deadline 应向内层传递剩余时间，不能每一层都重新获得完整 30 秒。

### 2. asyncio 取消语义

Python 3.12 官方文档强调：

- Task 被取消时会在下一个机会抛出 `asyncio.CancelledError`；
- coroutine 应用 `try/finally` 做清理；
- 若显式捕获 `CancelledError`，清理后通常必须重新抛出；
- 吞掉取消可能破坏 `TaskGroup` 和 `asyncio.timeout()` 的结构化并发语义。

示意：

```python
async def run_tool() -> ToolResult:
    try:
        async with asyncio.timeout(remaining_seconds):
            return await tool()
    except asyncio.CancelledError:
        raise
    finally:
        await close_local_resources()
```

不能在 `finally` 中再次执行有副作用的业务动作。

### 3. TaskGroup

并行检索多个允许来源时，`TaskGroup` 能在一个子任务失败后取消其余任务并等待收敛，比散落的 `create_task` 更容易管理。
但业务是否允许“一个来源失败就取消全部”仍需明确；可选来源可能适合收集部分结果，关键安全校验则应整体失败。

### 4. 本地取消不撤销远端动作

HTTP 请求超时或 task cancelled 后：

- 远端可能未收到；
- 可能正在处理；
- 可能已经完成。

因此对写操作：

1. 使用 idempotency key；
2. 保存 intent；
3. timeout 后标记 `outcome_unknown`；
4. 查询远端或本地业务记录；
5. 确认未执行后才重试；
6. 无法确认时进入人工审核。

## 五、补偿

补偿不是数据库 rollback，而是新的业务动作：

- 发布后撤回；
- 写入后标记作废；
- 预留后释放；
- 审批消费失败后恢复可审状态。

补偿动作本身也需要幂等键、权限、重试预算和 trace。某些动作不可完全恢复，应在设计时减少或延后不可逆步骤。

## 六、checkpoint 与重放

把节点分成：

- deterministic：纯计算，可安全重放；
- idempotent side effect：可带同一 key 重放；
- non-idempotent side effect：必须重构、隔离或审批；
- human decision：使用 checkpoint + interrupt；
- external observation：保存稳定结果 ID 或通过受控 task 记录。

恢复前需要检查：

- workflow/state schema version；
- tool/model/config version；
- action 是否已完成；
- approval 是否仍匹配；
- 来源许可/状态是否变化；
- deadline 和 retry budget 是否耗尽。

## 七、memory 边界与上下文裁剪

### 1. 四类“记忆”

| 类型 | 内容 | 生命周期 |
| --- | --- | --- |
| graph state | 当前流程必要事实 | thread/run |
| checkpoint history | 状态快照 | 按保留策略 |
| store | 跨 thread 的应用数据 | 业务规则 |
| model context | 本次发给模型的消息 | Token 窗口 |

把 checkpoint 历史全部塞回 Prompt 会造成 Token 膨胀，也可能泄露不该再次发送的内容。

### 2. 裁剪策略

- 只给模型当前任务所需字段；
- 大文本保存为允许来源 ID，按需读取；
- 对消息历史设置 Token 上限；
- 删除/裁剪前保留 tool call 与 tool result 的协议完整性；
- 摘要必须标注为派生内容，不可替代原始证据；
- 安全决定、审批和来源资格不能只存在于模型摘要；
- checkpoint 定义 retention/pruning，防止无限增长。

## 八、故障注入矩阵

| 故障 | 预期 |
| --- | --- |
| 第一次 503，第二次成功 | 在 budget 内退避重试 |
| Pydantic 校验失败 | 不重试 |
| 同一 key 并发两次 | 一次执行，另一次复用/等待结果 |
| 同一 key 不同 payload | conflict |
| 远端成功但响应丢失 | `outcome_unknown` -> reconciliation |
| workflow deadline 到期 | 子任务取消并清理 |
| coroutine 吞掉 CancelledError | 测试失败 |
| 补偿调用重复 | 只产生一次补偿效果 |
| checkpoint 后重启 | 不重复已完成副作用 |
| 历史过长 | 裁剪后仍保留安全与协议边界 |

## 九、三条失败 trace 回放

至少保存并回放：

1. transient timeout -> retry -> success；
2. remote outcome unknown -> reconciliation -> confirmed success；
3. cancellation during parallel retrieval -> all tasks settled -> safe terminal state。

每条 trace 记录 case ID、节点、attempt、状态转换、错误类型、幂等 key 摘要和耗时，不保存敏感正文。

## 十、本周验收标准

- 同一业务意图重复/并发提交只产生一次副作用；
- 同 key 不同 payload 明确冲突；
- retry 有分类、次数、总耗时、backoff 和 jitter；
- timeout 后取消能传播，`CancelledError` 不被吞掉；
- outcome unknown 必须 reconciliation，不能盲目重试；
- 补偿动作本身幂等；
- context/checkpoint 有大小与保留策略；
- 至少 3 条失败 trace 可离线回放；
- 完成第 13 周提炼评审。

## 常见坑

- 用 request ID 每次随机生成，导致每次重试 key 都不同；
- 只在单进程内存中去重；
- 所有异常都重试；
- 每层 retry 三次，形成指数级调用放大；
- 捕获 `BaseException` 后吞掉 CancelledError；
- timeout 后假定远端一定失败；
- 用补偿掩盖本可延后的不可逆操作；
- 把 checkpoint 全部历史发送给模型；
- 宣称 exactly-once，却没有原子状态、幂等 token 和 reconciliation。

## 自测题

1. idempotency key 为什么代表业务意图而不是网络 attempt？
2. 同 key 不同 payload 应如何处理？
3. timeout 后为什么不能直接认定远端失败？
4. `CancelledError` 为什么通常必须重新抛出？
5. retry budget 为什么需要总耗时和成本，而不只是次数？
6. checkpoint、store 和 model context 的裁剪边界分别是什么？

## 官方资料

- [LangGraph Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)
- [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [LangGraph Memory](https://docs.langchain.com/oss/python/langgraph/add-memory)
- [Python 3.12：Coroutines and Tasks](https://docs.python.org/3.12/library/asyncio-task.html)
- [AWS Builders' Library：Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
- [AWS：Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/)
