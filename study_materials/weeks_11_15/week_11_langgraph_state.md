# 第 11 周：LangGraph 状态图与可序列化 state

## 读到这里先懂这几个词

- **LangGraph**：用“状态 + 节点 + 边”显式描述工作流的 Python 框架；它不是新的模型。
- **state（状态）**：流程继续执行所需的结构化数据，例如当前终态、已验证来源和剩余预算。
- **node / edge（节点 / 边）**：节点执行一个步骤，边决定下一步去哪里；条件边会根据 state 选择分支。
- **可序列化**：state 能转换成 JSON 等稳定数据保存和恢复，不依赖无法持久化的连接、锁或运行中协程。
- **reducer**：多个更新写入同一 state 字段时使用的合并规则，例如追加消息而不是覆盖消息。

## 本周目标

完成一个离线最小状态图：

```text
START -> validate -> route -> success
                           -> reject
```

输出 Mermaid 图和逐节点 trace，理解 `State`、`Nodes`、`Edges`、conditional edges、reducer 和结束条件。
本周不接入 persistence、checkpoint、interrupt、真实模型或真实公开资料 API。

## 一、为什么先画状态图

当前自建 Agent Loop 适合“模型决定 -> 工具 -> observation -> 再决定”的小型有界循环。随着 RAG、引用审核、
安全审查和人工审批加入，隐含控制流会变成大量嵌套条件：

```text
if invalid:
    ...
elif unsafe:
    ...
elif no_evidence:
    ...
elif needs_review:
    ...
```

状态图的价值不是把函数换一个框架调用，而是显式表达：

- 当前状态有哪些字段；
- 哪个节点拥有哪种转换；
- 每条边的进入条件；
- 哪些节点允许副作用；
- 哪些状态是终态；
- 失败后从哪里恢复；
- 哪些状态需要保存和审计。

如果流程只有一个短、确定、无恢复需求的循环，自建 Loop 可能仍更简单。不要把“使用 LangGraph”本身当成验收目标。

## 二、Graph API 三个核心概念

LangGraph 官方将图拆为：

1. `State`：当前应用快照和各字段的更新规则；
2. `Nodes`：读取 state、执行逻辑并返回 state update 的同步或异步函数；
3. `Edges`：决定下一个节点，包含固定边和条件边。

节点应返回“更新”，不要在共享 dict 上原地任意修改。这样才能清楚判断本节点写了什么，也方便 checkpoint 和测试。

## 三、state 设计

### 1. 建议的最小合同

```python
class WorkflowState(TypedDict):
    request_id: str
    question: str
    validation_status: Literal["pending", "valid", "invalid"]
    route: Literal["success", "reject"] | None
    reason_code: str | None
    source_ids: list[str]
    final_status: Literal["running", "answered", "rejected"]
    state_version: int
```

这只是状态形状示例，不代表第 11 周要把它直接迁入主项目。

### 2. state 应保存什么

- 恢复流程所需的业务事实；
- 稳定 ID、状态枚举和 reason code；
- 可重建或可引用的结果 ID；
- 当前流程版本；
- 审计需要但不含敏感正文的最小字段。

### 3. state 不应保存什么

- HTTP/数据库 client、文件句柄、锁、协程或 Task；
- API Key、认证 token；
- 无限制增长的完整 Prompt/工具结果；
- 无法稳定序列化的任意 Python 对象；
- 可以从 `source_id` 重新读取的大段公开正文；
- 患者资料、公司知识库或私密账号数据。

原则：state 是可持久化的流程合同，不是“把运行时所有变量塞进 dict”。

### 4. TypedDict、dataclass 与 Pydantic

官方 Graph API 支持多种 state schema：

- `TypedDict`：轻量、静态类型清晰，适合首个实验；
- `dataclass`：需要默认值时更自然；
- Pydantic：需要递归运行时校验时有价值，但开销更高。

本仓库 API 输入输出继续用 Pydantic；图内部 state 是否用 Pydantic，应在实验中根据校验收益和复杂度决定，不必强制统一。

## 四、reducer

reducer 决定同一字段收到更新时如何合并：

- 默认通常是覆盖；
- 消息或事件列表可能需要 append/合并；
- 并行节点同时写同一字段时必须有明确 reducer；
- reducer 应确定、可测试，不能偷偷访问外部状态。

常见错误：

- 给 list 配置累加 reducer，却在节点里每次返回完整历史，导致重复；
- 两个并行节点覆盖同一个标量字段；
- state replay 时 reducer 重复追加相同事件；
- 把 append-only trace 与当前业务状态放在同一无界列表。

首个实验尽量避免并行分支和复杂 reducer，先证明状态更新语义。

## 五、nodes

建议每个节点只负责一种转换：

| 节点 | 输入重点 | 输出重点 | 是否允许副作用 |
| --- | --- | --- | --- |
| `validate` | question | validation status、reason code | 否 |
| `route` | validation status | route | 否 |
| `success` | valid state | final status | 否 |
| `reject` | invalid state | final status | 否 |

节点设计问题：

- 输入前置条件是什么？
- 成功时更新哪些字段？
- 可预期失败如何编码？
- 异常是否应抛出，还是变成业务状态？
- 多次执行是否产生同样结果？
- timeout/cancel 时是否留下半完成状态？

第 11 周所有节点保持纯计算或使用固定模拟数据，为第 12-13 周重放打基础。

## 六、edges 与条件路由

固定边用于无条件的顺序；条件边用于根据 state 选择路径。

```text
validate
  -> valid   -> success
  -> invalid -> reject
```

路由函数应该：

- 只读取 state，不调用模型或外部 API；
- 返回有限、可枚举的目标；
- 未知状态时 fail closed；
- 每个分支都有测试；
- 明确可到达的终态。

当前官方文档还提供 `Command` 将 state update 与路由结合。首个实验优先使用一种路由方式；不要从同一节点同时混用固定边
和动态路由，否则可能让两条路径都执行。

## 七、状态图与普通循环的区别

| 维度 | 有界自建 Loop | 显式状态图 |
| --- | --- | --- |
| 简单顺序 | 更直接 | 有额外结构 |
| 分支可视化 | 需手动画 | 图定义可生成 |
| 每步 state | 手工记录 | 状态更新是核心合同 |
| checkpoint/恢复 | 自行实现 | 可与 checkpointer 集成 |
| 人工中断 | 自行设计 | 可使用 interrupt |
| 调试成本 | 小流程较低 | 多分支流程更清楚 |
| 框架耦合 | 低 | 需要版本管理 |

判断标准不是有没有循环；LangGraph 也支持图中的循环。关键是流程是否需要显式状态、分支、恢复和人工介入。

## 八、映射到 med-evidence-agent

第 11 周只做设计映射，不接入主项目：

```text
question_validator
  -> unsafe/invalid -> reject
  -> valid          -> source_retriever

source_retriever
  -> no evidence -> evidence_insufficient
  -> evidence    -> evidence_synthesizer

evidence_synthesizer
  -> safety_reviewer
  -> drafter
  -> answer
```

需要保留当前能力边界：

- `question_validator` 不替代 FastAPI/Pydantic 输入校验；
- `source_retriever` 继续执行服务端白名单/许可过滤；
- `evidence_synthesizer` 不能制造来源；
- `safety_reviewer` fail closed；
- `drafter` 只能引用 state 中已验证的 source/chunk IDs。

## 九、trace 与 Mermaid

第 11 周 trace 只保存：

```json
{
  "request_id": "demo-001",
  "step": 1,
  "node": "validate",
  "outcome": "valid",
  "next": "success",
  "state_version": 1
}
```

不保存 question 正文、Prompt、工具参数或结果正文。

Mermaid 图必须与实际 builder 定义一致，至少显示：

- START/END；
- 全部节点；
- 条件边标签；
- success/reject 终态；
- 不存在无法退出的路径。

## 十、最小测试

- valid 输入只经过 `validate -> success`；
- invalid 输入只经过 `validate -> reject`；
- 未知 validation status fail closed；
- 每个终态都到 END；
- 节点不原地修改输入 state；
- state 可 JSON 序列化；
- 两次相同输入得到相同路径和状态；
- trace 不含 question/Prompt/密钥；
- Mermaid 节点集合与图定义一致。

## 十一、本周验收标准

- 最小 `validate -> route -> success/reject` 图离线运行；
- state schema 字段用途和敏感边界明确；
- 每个节点只负责一种主要转换；
- 所有条件边可枚举并有测试；
- 输出 Mermaid 与脱敏 node trace；
- state JSON round-trip 后保持等价；
- 与自建 Loop 的取舍有书面结论；
- 完成第 11 周主项目提炼评审后才决定哪些合同迁入 `src/`。

## 常见坑

- 先写节点，再临时往 state 塞字段；
- 节点返回完整 state，掩盖它实际修改的字段；
- 把业务失败全部抛成异常；
- 路由函数调用外部 API；
- list reducer 导致 replay 后重复累加；
- state 保存 client、Task、密钥或大段正文；
- 图可以进入某分支但没有 END；
- 为了画图而使用框架，实际流程仍全部藏在一个大节点里。

## 自测题

1. State、Node、Edge 各自拥有哪类责任？
2. 为什么 state 应保存稳定 ID 而不是任意运行时对象？
3. reducer 配错为什么会在并行或 replay 时制造重复？
4. 哪些场景继续使用自建 Loop 反而更合理？
5. 为什么路由函数不应该调用模型？
6. 如何证明 Mermaid 与实际控制流一致？

## 官方资料

- [LangGraph Overview](https://docs.langchain.com/oss/python/langgraph/overview)
- [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)
- [LangGraph：Use the graph API](https://docs.langchain.com/oss/python/langgraph/use-graph-api)
- [LangGraph：Thinking in LangGraph](https://docs.langchain.com/oss/python/langgraph/thinking-in-langgraph)
