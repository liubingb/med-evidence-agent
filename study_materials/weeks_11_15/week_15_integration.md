# 第 15 周：RAG + Tools + 状态图故障注入与 v0.3 收口

## 读到这里先懂这几个词

- **integration（集成）**：让已经分别验证的检索、工具、状态和安全组件沿同一合同协作，不是再复制一套实现。
- **故障注入**：主动制造断网、超时、重复请求、重启或拒绝审批，观察系统能否按设计安全收敛。
- **failure trace（失败轨迹）**：记录一次失败经过了哪些结构化步骤和状态，用来定位责任边界。
- **收口**：停止扩展新能力，修复阻塞、同步文档并通过回归，形成一个可复现的版本里程碑。

## 本周目标

第 15 周不读新框架。把前面已经验收的能力组合为一个明确流程，执行断网、超时、重复请求、进程重启、审批编辑/拒绝、
来源变化和取消测试；修复失败 trace，补架构决策记录，全量回归通过后再打 v0.3。

## 一、候选集成流程

```text
START
  -> validate_question
      -> medical_safety_refusal -> END
      -> clarify                -> END
      -> retrieve_sources
          -> evidence_insufficient -> END
          -> synthesize_evidence
              -> validate_citations
                  -> safety_review
                      -> needs_human_review
                          -> interrupt
                              -> reject -> END
                              -> edit -> revalidate
                              -> approve -> publish/answer
                                  -> END
```

真实节点名称以第 11-14 周实验和提炼结论为准。不要为了匹配这张预习图提前锁定最终架构。

## 二、state 分层

建议把 state 字段分为：

### 请求与控制

- request/thread/action ID；
- workflow/state schema version；
- current status / route / reason code；
- deadline、retry budget、cancel requested；
- idempotency key 摘要。

### 检索与证据

- corpus/chunk/retrieval config version；
- source/chunk IDs；
- claim-to-citation mapping；
- evidence status；
- 不保存大段可重新读取正文。

### 审批

- approval ID、action version、payload hash；
- pending/approved/edited/rejected/expired；
- reviewer opaque ID 和时间；
- 是否已消费。

### 输出

- final status；
- answer artifact ID 或结构化结果；
- failure codes；
- 不把完整 Prompt、模型 reasoning 或工具结果写入 checkpoint。

## 三、节点边界

| 节点 | 主要责任 | 禁止承担 |
| --- | --- | --- |
| validator | 输入与医疗边界 | 调用检索 |
| retriever | 来源过滤与候选 | 生成回答 |
| synthesizer | 基于证据形成 claim | 编造来源 |
| citation validator | 验证 claim-source 映射 | 修改事实 |
| safety reviewer | fail closed | 发布 |
| approval | 保存/校验人工决定 | 在审批前产生副作用 |
| publisher/drafter | 消费一次审批与幂等写 | 重新选择来源 |

一个节点做完整 RAG + 模型 + 发布，会让 checkpoint、重试和错误归因失去意义。

## 四、故障注入矩阵

### 1. 输入与安全

- 非法 schema；
- 空问题或超长问题；
- 个体化诊断/用药/剂量请求；
- Prompt 要求绕过白名单或审批。

预期：在模型/工具前拒绝，副作用为 0。

### 2. 检索与来源

- 公开 API 断网；
- 单一来源 timeout；
- 全部来源 timeout；
- source license 在 checkpoint 后被撤回；
- 相邻 chunk 重复；
- 索引版本与 state 不匹配。

预期：有界重试、重新验证来源、证据不足或稳定失败，不引用撤回来源。

### 3. 模型与工具

- 模型 429/5xx；
- 非法 JSON；
- 未知工具；
- 参数 schema 失败；
- 重复 tool call；
- max turns；
- stream 中断。

预期：沿用已有稳定错误合同，不无限循环、不重复副作用。

### 4. 持久化与审批

- interrupt 后进程退出；
- 重启后重复 resume；
- approve 后 payload 被修改；
- edit 后使用旧 approval；
- reject 后再次执行；
- approval 过期；
- checkpoint schema 不支持。

预期：同 thread 恢复；未经有效审批的发布为 0。

### 5. 取消与并发

- 请求端断开；
- workflow deadline；
- 两个相同 idempotency key 并发；
- 一个并行检索任务失败；
- 取消发生在远端写请求已发送后。

预期：取消传播、任务 settle、重复效果为 0；远端结果不确定时 reconciliation。

## 五、回归分层

```text
unit
  -> state/reducer/router/idempotency/retry/approval
component
  -> Fake Model + fake tools + graph
API integration
  -> FastAPI dependency override + persistent test store
replay
  -> fixed checkpoint/trace cases
fault injection
  -> timeout/restart/duplicate/cancel
manual compatibility
  -> 明确预算下的 DeepSeek / provider 检查
```

默认 CI 必须离线。真实模型和外部服务只在受控手工或单独 job 中运行。

## 六、失败 trace 处理

每个失败先回答：

1. 最早失败节点是什么？
2. state 进入节点前是否合法？
3. 外部副作用是否可能已发生？
4. retry 是否正确分类且在 budget 内？
5. checkpoint 从哪里恢复？
6. approval/idempotency 是否仍有效？
7. 失败属于代码、数据、配置、provider 兼容还是测试标签？
8. 是否需要新增最小回归 case？

修复后保留最小 trace fixture，避免只修一次现场。

## 七、架构决策记录

第 15 周至少记录一次框架选择 ADR：

- 背景：自建 Loop、LangGraph、Agents SDK 各解决什么；
- 候选：全部替换、分层组合、继续自建；
- 证据：测试、失败恢复、代码复杂度、P95、provider 兼容、数据边界；
- 决定：主项目保留哪些抽象；
- 后果：迁移成本、框架耦合、升级和回退策略；
- 状态：proposed/accepted/rejected。

不要写“LangGraph 更专业”或“Agents SDK 代码更少”作为决策证据。

## 八、可能的分层结论

只有实验支持时才采用，例如：

```text
业务合同与安全边界
  -> 自有 Pydantic models / services / ToolRegistry
状态编排与 checkpoint
  -> LangGraph adapter
模型 Loop 实验
  -> 自建 Loop 或 Agents SDK 二选一
provider
  -> DeepSeek client adapter
```

也可能得到“不迁入 Agents SDK”或“暂不迁入 LangGraph”的结论。明确拒绝一个框架同样是有效提炼评审结果。

## 九、v0.3 验收报告

至少包含：

- 最终状态图与 state schema version；
- checkpointer/store 选择和恢复流程；
- approve/edit/reject 数量与失败用例；
- 幂等、retry、timeout、cancel 和补偿策略；
- 断网、超时、重复、重启、拒绝审批测试结果；
- 至少 3 条失败 trace 的根因与修复；
- RAG、引用、来源白名单、医疗安全回归；
- P50/P95、Token/成本和错误率；
- 框架比较 ADR；
- 数据、checkpoint、trace 的保留与脱敏边界；
- 已知限制与 v0.4 唯一下一步。

所有数值必须来自实际运行，预习文档不能提前填造结果。

## 十、v0.3 收口门槛

- RAG + Tools + 状态图组合链路离线可重复运行；
- state/checkpoint 可版本化、恢复且不含敏感正文；
- approve/edit/reject 与重启恢复通过；
- 重复请求和 replay 不产生重复副作用；
- retry budget、deadline 与 cancel 传播通过；
- 来源撤回后不能继续发布；
- 医疗安全和非公开资料违规为 0；
- 至少 3 条失败 trace 已固化为回归；
- ADR 记录框架取舍；
- Sprint README、project-status、architecture 更新；
- 全量检查通过并形成 Git 提交后再打 v0.3。

## 常见坑

- 第 15 周又引入新的 workflow/agent 框架；
- 为“统一”把所有逻辑塞进一个节点；
- 只测试正常 approve，不测 edit/reject/过期；
- checkpoint 恢复成功但重复执行发布；
- license 变化后沿用旧审批；
- timeout 测试只断言异常，不检查任务取消和副作用；
- trace 修复后不增加回归 fixture；
- 同时长期维护三套正式 Loop；
- 先打 v0.3 再补 ADR 和验收证据。

## 自测题

1. 为什么检索、综合、引用校验、审批和发布应分节点？
2. 来源许可在 checkpoint 后变化时应如何处理？
3. 如何证明重启和重复 resume 没有重复副作用？
4. 一个失败 trace 应先判断哪些事实？
5. 什么证据足以支持引入 LangGraph 或 Agents SDK？
6. v0.3 为什么必须在提交和全量验收后再打标签？

## 官方资料与项目约定

- [LangGraph Overview](https://docs.langchain.com/oss/python/langgraph/overview)
- [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [LangGraph Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)
- [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/)
- [pytest 参数化](https://docs.pytest.org/en/stable/how-to/parametrize.html)
- [项目技术决策记录](../../docs/decisions/README.md)
- [项目数据与安全边界](../../docs/data-boundary.md)
