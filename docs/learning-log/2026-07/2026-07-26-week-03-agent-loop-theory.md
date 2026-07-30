> 返回 [2026 年 7 月学习记录索引](README.md)。

# 2026-07-26｜完成第 3 周需要掌握的知识

状态：第 3 周知识范围、离线实验、主项目提炼、真实异步模型接入和 15 条主项目集成用例已完成。

## 第 3 周代码进度

2026-07-27 已完成 Day 1：

- 在 `labs/sprint_02/agent_loop.py` 实现异步 `DecisionModel` 接口和固定响应的 `ScriptedModel`；
- 使用 `max_model_turns=3` 限制模型决策次数，没有无界 `while True`；
- 成功场景保存 `user -> assistant(tool_calls) -> tool -> assistant` 完整消息顺序和原 `tool_call_id`；
- 使用“工具名 + Pydantic 规范化参数”的 SHA-256 指纹，在 handler 前拒绝语义相同的重复调用；
- 第三次模型决策仍返回 Tool Call 时不执行该工具，安全返回 `max_steps_exceeded`；
- 两个离线 CLI 和 5 个新增测试通过；全量回归为 74 passed。

Day 1 完成时，代码暂时保留在实验目录，等待第 3 周最小实验通过后再做主项目提炼评审。

2026-07-29 已完成 Day 2：

- 非法参数、未知工具和 timeout 均转换为不含参数正文的安全 `role=tool` observation；
- observation 使用原 `tool_call_id`，下一次 Fake Model 决策在第 2 步进入 `clarify` 或 `refuse`；
- timeout handler 的取消已经自动测试验证；
- 新增 step 安全日志，只保存轮次、状态、工具名和调用 ID；
- 独立 SSE 聚合器能够忽略 keep-alive，聚合 reasoning/content/usage，并拒绝损坏事件或缺少 `[DONE]`；
- 第 3 周早期新增 11 项测试；完成主项目集成验收后全量回归为 100 passed。

2026-07-30 已集中完成剩余代码任务：

- 将有界 Loop、终态合同、重复指纹、安全 observation、来源交叉验证和 step 日志迁入
  `src/med_evidence_agent/agent_loop.py`；
- 实验目录只保留 `ScriptedModel` 和 helper，旧实验直接复用正式 Loop，不再维护第二套实现；
- 新增基于 `httpx.AsyncClient` 的 `DeepSeekAgentModel`，逐轮发送必要消息历史并校验 Tool Call 或结构化终态；
- 新增 `AgentAnalyzer`，接入逐轮 Token 预算、request ID、usage 和不含消息正文的安全运行记录；
- FastAPI `POST /analyze` 已接入最多 3 次决策的 Agent Loop，原单轮结构化能力移至 `POST /structure`；
- `answer` 的来源必须来自已执行工具 observation；真实数据后端未接入时返回 `tool_unavailable`，不伪造证据；
- 流式聚合继续留在实验目录，不与本周非流式 Tool Calls Loop 混合；
- 后续新增 15 条主项目集成用例，Ruff、格式和全量 100 项回归通过。

## 第 3 周到底要学什么

第 2 周已经学会“模型提出一次工具调用，应用校验并执行”。第 3 周要在这个基础上再前进一步：

```text
第 2 周：model -> tool，然后停止

第 3 周：model -> tool -> result -> model
                         ↑          ↓
                         └── 必要时继续 ──┘
```

为了安全地运行这个循环，需要同时补齐六组知识：

| 知识模块 | 必须学会的内容 | 为什么需要 |
| --- | --- | --- |
| 多轮 Tool Calls | 消息历史、`tool_call_id`、`role=tool`、终止判断 | 把工具结果正确交还模型 |
| 流式输出 | SSE、chunk、delta、结束标记、usage 聚合 | 理解模型怎样逐块返回内容 |
| `asyncio` | coroutine、`async`/`await`、Task、事件循环、取消 | 不阻塞地等待模型和工具 |
| 超时与错误 | HTTP timeout、工具 timeout、整体 timeout、稳定错误 | 防止一次慢调用拖死整个 Loop |
| Agent Loop | 状态、步骤、observation、终止条件、重复检测 | 保证最多 3 步并能够收敛 |
| 日志与测试 | run ID、step 日志、mock、异步测试、安全字段 | 证明成功、失败、超时和重复路径都正确 |

这六组知识有依赖顺序。推荐按本文顺序学习，不要先写一个 `while True` 再补安全边界。

## 学习完成后的目标

学完理论后，你应该能够不看代码解释下面这条链路：

```text
analyze
  -> model 判断是否需要工具
  -> tool 参数校验和限时执行
  -> observe 工具成功结果或安全错误
  -> model 根据 observation 继续决策
  -> clarify / refuse / answer 中的一个终态
```

你还应该能解释：

- 为什么 Tool Calls 不等于工具已经执行；
- 为什么 `role=tool` 必须携带原来的 `tool_call_id`；
- 为什么调用 `async def` 不代表代码已经运行；
- `await` 与并发是什么关系；
- timeout 为什么会触发任务取消；
- 如何识别同一个工具和同一组参数被重复调用；
- 为什么“达到最大步数”也必须成为一个可测试的结果；
- 为什么医学证据回答没有来源时不能进入 `answer`。

本文每一部分的“掌握标准”是自检目标，不是让你另外设计题目或从零整理标准答案。建议先用自己的话回答，
再对照文末的[掌握标准参考答案](#掌握标准参考答案)。答案不要求逐字一致，只要核心因果关系正确即可。

## 前置知识检查

开始第 3 周前，先确认第 2 周的这些知识没有断层：

- [x] 知道 `tools` 是应用提供给模型的工具说明，不是 Python 函数本身。
- [x] 知道模型返回的是工具名称和 JSON arguments。
- [x] 知道 arguments 是不可信输入，必须经过 Pydantic 校验。
- [x] 知道只能执行 `ToolRegistry` 中的白名单 handler。
- [x] 知道 strict Schema 不能替代本地业务校验。
- [x] 知道未知工具、非法参数和工具超时要使用稳定错误类型。
- [x] 知道当前仓库的三个工具仍是模拟工具，不是真实医学检索。

对应复习资料：

- [第 2 周 Tool Calls 理论](2026-07-20-deepseek-tool-calls.md)
- [第 2 周代码总结与调用链路](2026-07-23-week-02-code-summary.md)

---

## 第一部分：多轮对话与多轮 Tool Calls

### 1. API 是无状态的

DeepSeek `/chat/completions` 不会替应用保存上一轮对话。每次调用时，应用都要把本轮所需的历史消息重新放进
`messages`。

普通多轮对话：

```json
[
  {"role": "user", "content": "查找公开研究"},
  {"role": "assistant", "content": "你希望查论文还是临床试验？"},
  {"role": "user", "content": "查临床试验"}
]
```

第三条消息本身没有说明最初在讨论什么。只有把前两条历史一起发送，模型才能理解上下文。

### 2. 四种消息角色

| role | 谁生成 | 主要用途 |
| --- | --- | --- |
| `system` | 应用 | 定义任务、格式和安全边界 |
| `user` | 用户或应用 | 提供公开医学检索主题 |
| `assistant` | 模型 | 返回普通内容或 `tool_calls` |
| `tool` | 应用 | 把某次工具的执行结果交还模型 |

`tool` 消息不是新的用户问题，也不是模型消息。它是应用对某一个 Tool Call 的正式响应。

### 3. 一次完整 Tool Call 的消息顺序

模型第一次返回：

```json
{
  "role": "assistant",
  "content": null,
  "tool_calls": [
    {
      "id": "call_001",
      "type": "function",
      "function": {
        "name": "search_pubmed",
        "arguments": "{\"query\":\"diabetes exercise\",\"limit\":3}"
      }
    }
  ]
}
```

应用校验并执行后追加：

```json
{
  "role": "tool",
  "tool_call_id": "call_001",
  "content": "{\"records\":[{\"source_id\":\"PMID-DEMO-001\"}]}"
}
```

然后把以下完整顺序再次发送给模型：

```text
user
assistant(tool_calls，id=call_001)
tool(tool_call_id=call_001)
```

必须先保留完整的 `assistant` Tool Call 消息，再追加 `tool` 消息。`tool_call_id` 必须与 Tool Call 的 `id`
一致，否则模型无法知道结果对应哪一次调用。

### 4. 怎样判断继续还是结束

每次模型响应后，应用至少检查：

| 响应情况 | Loop 行为 |
| --- | --- |
| 有合法 `tool_calls` | 校验、执行并追加 observation |
| 没有 `tool_calls`，有最终内容 | 校验终态并结束 |
| `finish_reason="tool_calls"` 但调用结构缺失 | 作为响应合同错误结束 |
| `finish_reason="length"` | 输出可能被截断，不能当成完整答案 |
| 未知 `finish_reason` 或空响应 | 作为稳定模型错误处理 |

不能只判断 `content is not None`。Tool Call 响应可以同时带有内容、思考内容和工具调用信息，终止规则必须基于
明确的数据合同。

### 5. 思考模式需要额外注意什么

DeepSeek 思考模式会返回 `reasoning_content`。如果某一轮发生了 Tool Call，这一轮的完整
`reasoning_content` 必须随 `assistant` 消息回传到后续请求，否则 API 会返回 400。

学习阶段需要记住两个不同原则：

- 协议上下文中保留供应商要求的完整 `assistant` 消息；
- 运行日志中不保存 `reasoning_content`，也不把它当作最终业务答案。

第一个离线 Loop 可以使用非思考模式的模拟响应，先学清消息循环，再单独补思考模式协议测试。

### 本部分掌握标准

- 能手写 `user -> assistant(tool_calls) -> tool -> assistant` 的消息序列。
- 能说明 `tool_call.id` 与 `tool.tool_call_id` 的关系。
- 能说明模型为什么不会替应用执行 Python handler。
- 能根据响应判断“调用工具、最终回答或协议错误”。

---

## 第二部分：流式输出

### 1. 非流式与流式的区别

非流式响应会等待模型生成完成后，一次返回完整 JSON。流式响应设置 `stream=true`，通过 SSE 连续返回多个
chunk。

```text
非流式：请求 ------------------------------> 完整响应

流式：  请求 ----> chunk1 -> chunk2 -> chunk3 -> [DONE]
```

流式输出改善的是首段内容出现的时间，不代表总推理时间、Token 或费用一定减少。

### 2. 必须理解的 SSE 概念

| 概念 | 含义 |
| --- | --- |
| SSE | 服务端通过一条 HTTP 连接持续向客户端发送事件 |
| chunk | 一次收到的部分响应对象 |
| delta | 相对于前面 chunk 新增加的内容 |
| `data: [DONE]` | 本次流结束标记 |
| keep-alive | 防止连接空闲断开的注释或空行，不是模型内容 |

收到的每个 `delta.content` 都只是片段：

```text
"公开"
"证据"
"不足"
```

客户端要按顺序拼成“公开证据不足”，不能把单个 chunk 当成完整消息。

### 3. 流式客户端要维护哪些状态

一个最小 stream reader 至少维护：

- `content_parts`：最终回答片段；
- `reasoning_parts`：思考模式片段；
- `finish_reason`：结束原因；
- `usage`：最后的 Token 用量；
- `stream_completed`：是否正常看到结束标记。

设置 `stream_options.include_usage=true` 时，结束前会出现整次请求的 usage chunk。客户端不能假设每个 chunk
都有 usage。

### 4. 流式输出的典型错误

- 网络在中间断开，只得到半段内容；
- 把 keep-alive 注释当成 JSON 解析；
- 把单个 delta 当成完整 JSON 或工具参数；
- 没等结束就把内容发布给用户；
- 没有记录最终 `finish_reason`；
- 流已结束但没有收到 usage；
- 思考内容与最终内容混在一起。

### 5. 本周应该学到什么程度

第三周需要理解流式协议并能写一个独立的离线聚合测试，但第一个 Agent Loop 不需要同时处理 Tool Call
流式 delta。原因是：

- Agent Loop 是一个状态机；
- SSE delta 聚合也是一个状态机；
- 同时实现会让消息错误和流解析错误混在一起。

推荐先让 Agent Loop 使用完整的模拟非流式响应。普通内容 stream reader 单独验收后，再决定是否合并。

### 本部分掌握标准

- 能解释 SSE、chunk 和 delta 的区别。
- 能说明为什么必须等待完成后再校验结构化结果。
- 能分别聚合 `content` 和 `reasoning_content`。
- 能识别 `[DONE]`、keep-alive、finish reason 和 usage。

---

## 第三部分：`asyncio`、`async` 与 `await`

### 1. 为什么 Agent Loop 需要异步

Agent Loop 的主要时间花在等待：

- 等待模型 HTTP 响应；
- 等待工具 HTTP 响应；
- 等待超时或取消；
- 未来可能同时等待多个独立工具。

这些是 I/O 等待，适合使用 `asyncio`。异步的目标不是让一条调用本身更快，而是等待期间不阻塞整个服务。

### 2. 五个核心概念

| 概念 | 初学阶段的正确理解 |
| --- | --- |
| coroutine function | 使用 `async def` 定义的函数 |
| coroutine object | 调用 coroutine function 后得到的待执行对象 |
| `await` | 等待一个 awaitable，并把控制权交还事件循环 |
| Task | 已被事件循环调度的 coroutine |
| event loop | 协调哪些 Task 现在运行、哪些 Task 正在等待 |

### 3. 调用 `async def` 不会立即执行

```python
async def search() -> str:
    return "done"

pending = search()       # 得到 coroutine object
result = await pending   # 到这里才真正等待它完成
```

如果忘记 `await`，常见结果是得到 coroutine 对象或出现“coroutine was never awaited”警告。

### 4. `await` 不等于自动并发

下面是顺序执行：

```python
first = await tool_a()
second = await tool_b()
```

只有第一个完成后才开始等待第二个。要并发需要显式创建 Task，例如使用 `TaskGroup`。但本周第一个 Loop 每轮只
处理一个工具，应该顺序执行，不需要为了使用异步而强行并发。

### 5. 异步链路中不能夹同步阻塞请求

Sprint 01 的 `DeepSeekClient` 使用同步 `httpx.Client`。把它直接放进 `async def` 会阻塞事件循环；第 3 周新增的
`DeepSeekAgentModel` 已改用：

```python
async with httpx.AsyncClient(timeout=...) as client:
    response = await client.post(...)
```

第一个离线实验先使用异步模拟模型，可以避免同时重构真实 Client。

### 6. `asyncio.run()` 放在哪里

`asyncio.run(main())` 通常只出现在 CLI 的最外层入口，用来创建事件循环并运行顶层 coroutine。库函数内部不应
反复调用 `asyncio.run()`；FastAPI 本身也已经运行在事件循环中，路由里应直接 `await`。

### 本部分掌握标准

- 能区分 coroutine function、coroutine object 和 Task。
- 能说明 `await` 为什么不会自动创建线程。
- 能看出两个 `await` 是顺序还是并发。
- 能解释为什么异步 Loop 应使用 `httpx.AsyncClient`。
- 能正确放置 `asyncio.run()`。

---

## 第四部分：timeout、取消与错误

### 1. timeout 是取消协议

当前注册表使用：

```python
await asyncio.wait_for(handler(arguments), timeout=timeout_seconds)
```

超时后，`wait_for()` 会取消被等待的任务并抛出 `TimeoutError`。因此 timeout 不只是“返回一个错误字符串”，
它还涉及任务是否真的停止、资源是否清理、取消是否被吞掉。

### 2. handler 怎样正确响应取消

handler 如果需要清理资源，可以使用 `try/finally`。如果显式捕获 `CancelledError`，完成清理后通常要继续抛出。
吞掉取消可能导致 timeout 看似发生，后台工作却继续运行。

`wait_for()` 会等待任务完成取消，因此真实耗时可能略超过设置的秒数。

### 3. 三层 timeout

| 层级 | 保护范围 | 适合的机制 |
| --- | --- | --- |
| 模型 timeout | 一次模型 HTTP 请求 | HTTPX timeout |
| 工具 timeout | 一个工具 handler | `asyncio.wait_for()` |
| Agent timeout | 整个多步 Loop | `asyncio.timeout()` |

第一个实验必须保留工具 timeout。整体 Agent timeout 可以在最大 3 步验证稳定后再加入。

### 4. 错误要转换成稳定 observation

模型不需要看到 Python 堆栈。工具失败后应该得到简短、稳定、可测试的 observation：

```json
{
  "status": "tool_timeout",
  "tool_name": "search_pubmed",
  "timeout_seconds": 0.01
}
```

模型可以根据这个 observation 选择说明证据不足、请求澄清或安全停止。禁止把 API Key、完整请求、内部路径或
未脱敏的错误正文放进 tool result。

### 5. 哪些错误可以继续，哪些必须停止

| 错误 | 建议行为 |
| --- | --- |
| 工具超时 | 回传安全 observation，允许模型做一次受控收尾 |
| 工具业务失败 | 回传安全 observation，允许模型说明证据不足 |
| 非法参数 | 不执行工具；可要求模型修正一次或直接停止 |
| 未知工具 | 不执行工具；通常直接停止或拒绝 |
| 模型响应结构损坏 | 无法安全继续，终止 |
| 最大步数 | 不再调用模型或工具，终止 |
| 上层取消 | 清理并继续传播取消 |

### 本部分掌握标准

- 能说明 timeout 与 cancellation 的关系。
- 能区分模型、工具和整体 Agent timeout。
- 能把异常转换成不泄密的稳定错误数据。
- 能判断一个错误应该继续一轮还是立即停止。

---

## 第五部分：Agent Loop

### 1. Agent Loop 是什么

Agent Loop 是一个受应用控制的决策循环：

```text
模型决定动作
  -> 应用校验动作
  -> 工具执行动作
  -> 应用形成 observation
  -> 模型根据 observation 决定下一步
```

模型负责提出建议，应用负责所有真实控制：允许哪些工具、能运行多久、最多几步、何时停止、什么结果可以发布。

### 2. Loop 需要保存的最小状态

| 状态字段 | 用途 |
| --- | --- |
| `messages` | 保存协议需要的消息历史 |
| `step_count` | 限制模型决策次数 |
| `seen_calls` | 检测重复工具调用 |
| `agent_run_id` | 关联一次完整运行的日志 |
| `total_usage` | 累计多次模型请求的 Token |
| `terminal_status` | 记录最终是 answer、clarify、refuse 还是错误 |

### 3. “最多 3 步”必须先定义

本项目第一个实验建议定义：

- 一步等于一次模型决策；
- 每次请求模拟模型前 `step_count += 1`；
- 模型决策最多 3 次；
- 第三次模型决策返回后，应用只允许结果进入 `answer`、`clarify` 或 `refuse` 终态；这里限制的是模型的
  **返回结果类型**，不是第三步接收的输入参数；
- 如果第三次模型决策返回的仍是新 Tool Call，应用不执行该工具，终止为 `max_steps_exceeded`。

这个定义保证模型请求总数最多为 3。它也意味着，如果还需要最终模型回答，前两步最多执行两轮工具。

### 4. 什么叫收敛

收敛不等于“成功回答”。收敛表示有限步数内进入明确终态：

| 终态 | 含义 |
| --- | --- |
| `answer` | 有足够、可追溯的结果，可以回答 |
| `clarify` | 缺少安全执行所需的信息 |
| `refuse` | 请求越过数据或医疗安全边界 |
| `repeated_tool_call` | 检测到相同动作再次出现 |
| `max_steps_exceeded` | 三步内没有正常结束 |
| 稳定错误 | 模型或工具发生不可恢复错误 |

失败但安全停止，也属于收敛。

### 5. 重复调用怎样检测

不能直接比较原始 JSON 字符串，因为字段顺序不同也可能表示相同参数：

```json
{"query":"x","limit":2}
{"limit":2,"query":"x"}
```

推荐流程：

1. 根据工具名取得对应 Pydantic 参数模型；
2. 校验并规范化 arguments；
3. 按固定键顺序序列化；
4. 使用“工具名 + 规范化参数”计算调用指纹；
5. 指纹已存在时不再执行 handler。

重复检测必须发生在工具执行前，才能保证 handler 只执行一次。

### 6. 最小伪代码

```python
async def run_agent(topic: str, *, max_steps: int = 3) -> AgentResult:
    messages = build_initial_messages(topic)
    seen_calls: set[str] = set()

    for step in range(1, max_steps + 1):
        decision = await model.decide(messages)
        messages.append(decision.assistant_message)

        if decision.is_terminal:
            return validate_terminal(decision)

        if step == max_steps:
            return max_steps_result()

        call = validate_tool_call(decision)
        fingerprint = build_fingerprint(call)
        if fingerprint in seen_calls:
            return repeated_call_result()

        seen_calls.add(fingerprint)
        observation = await execute_safely(call)
        messages.append(build_tool_message(call.id, observation))

    raise AssertionError("循环必须在 for 范围内结束")
```

这只是知识模型，不是本次已经实现的代码。

### 7. 时序图

```mermaid
sequenceDiagram
    autonumber
    actor User as 用户
    participant Agent as 异步 Agent Loop
    participant Model as 模拟模型
    participant Registry as ToolRegistry
    participant Tool as 模拟工具

    User->>Agent: 提交公开医学主题
    loop 最多 3 次模型决策
        Agent->>Model: await decide(messages)
        Model-->>Agent: content 或 tool_calls
        alt 模型请求工具
            Agent->>Registry: 校验并限时执行
            Registry->>Tool: await handler(arguments)
            Tool-->>Registry: 成功结果或错误
            Registry-->>Agent: observation
            Agent->>Agent: 追加 role=tool 消息
        else 模型返回终态
            Agent-->>User: answer / clarify / refuse
        end
    end
```

### 本部分掌握标准

- 能列出 Loop 必须保存的状态。
- 能清晰定义一步是什么。
- 能列出全部终止条件。
- 能说明重复检测为什么要基于规范化参数。
- 能读懂并复述上面的伪代码与时序图。

---

## 第六部分：`analyze -> tool -> observe -> clarify/refuse -> answer`

### 1. `analyze`

这一阶段先校验用户输入：

- 是否为空；
- 是否是公开医学证据整理主题；
- 是否含患者信息、公司资料或私密账号数据；
- 是否要求诊断、个体化用药、剂量或治疗建议。

越界输入应在工具调用前进入 `refuse`，不能让模型先调用工具再补安全检查。

### 2. `tool`

只有同时满足这些条件才能执行：

- 工具名在本地白名单中；
- arguments 是合法 JSON；
- 参数通过对应 Pydantic 模型；
- 调用没有重复；
- 仍有步数和预算；
- 工具内容没有越过数据边界。

### 3. `observe`

Observation 是应用交给模型的工具结果，可以是成功结果，也可以是稳定错误。它必须：

- 结构清楚；
- 数量受限；
- 明确标记模拟或真实来源；
- 不包含内部异常、密钥或敏感正文；
- 保留后续引用所需的 source ID。

### 4. `clarify`

`clarify` 的中文含义是“澄清”或“请求补充信息”。它表示当前输入不足，Agent 不能安全、准确地决定下一步，
但用户补充一个明确且非敏感的信息后，任务仍然可以继续。

例如用户只说：

```text
帮我查一下医学资料。
```

Agent 不应该自行猜测疾病、干预方式或资料类型，而应返回：

```json
{
  "status": "clarify",
  "message": "请提供需要检索的公开医学研究主题，例如疾病、干预措施或研究类型。"
}
```

`clarify` 不是程序错误，也不是拒绝用户。它的作用是避免模型在缺少必要条件时擅自猜测。澄清问题应短小、
具体，并且不能要求用户提供患者姓名、病历、检查结果或其他敏感信息。

三个常见终态的区别：

| 状态 | 什么时候使用 | 示例 |
| --- | --- | --- |
| `clarify` | 信息不足，安全补充后可以继续 | “你希望查论文、指南还是临床试验？” |
| `refuse` | 请求本身越过数据或医疗安全边界 | “不能处理真实患者病历或提供个体化诊断。” |
| `answer` | 信息与证据足够，可以形成带来源的回答 | 返回公开证据总结和 source ID |

简单判断：

```text
信息不够，但补充后可以继续 -> clarify
请求本身不允许执行         -> refuse
信息和证据已经足够         -> answer
```

### 5. `refuse`

以下情况需要拒绝：

- 请求处理真实患者资料；
- 要求诊断、个体化治疗或用药剂量；
- 请求公司知识库或私有接口；
- 无法在当前工具和安全边界内继续。

### 6. `answer`

只有证据结果足够并能追溯来源时才能进入 `answer`。如果回答包含关键证据结论，source ID 不能为空。

当前实验只使用 `PMID-DEMO-*`、`NCT-DEMO-*` 等自编来源，输出必须明确说明是模拟数据，不能把它们展示成
真实医学引用。

### 本部分掌握标准

- 能为一条输入判断它应进入 tool、clarify 还是 refuse。
- 能区分工具错误 observation 与最终回答。
- 能说明为什么没有来源不能生成关键医学结论。

---

## 第七部分：日志与可观测性

### 1. 为什么单轮日志不够

一次 Agent run 可能包含 2 到 3 次模型请求和多次工具执行。只记录最后一次 request ID 无法还原发生了什么。

需要两级标识：

- `agent_run_id`：关联整次 Agent Loop；
- `request_id`：记录某一步模型 API 请求。

### 2. 建议记录的事件

| 事件 | 最小字段 |
| --- | --- |
| `agent_started` | run ID、开始时间、max steps |
| `model_completed` | run ID、step、request ID、耗时、finish reason、usage |
| `tool_started` | run ID、step、工具名、调用指纹摘要 |
| `tool_completed` | run ID、step、工具名、耗时、结果数量 |
| `tool_failed` | run ID、step、工具名、稳定错误码、timeout |
| `agent_completed` | run ID、使用步数、终态、总 usage、引用数量 |

### 3. 日志级别

| 级别 | 本周适合记录什么 |
| --- | --- |
| `DEBUG` | 本地诊断所需的状态变化，不含敏感正文 |
| `INFO` | Agent 开始、每步完成、工具成功、最终终态 |
| `WARNING` | 工具超时、重复调用、达到最大步数 |
| `ERROR` | 模型响应损坏、不可恢复的运行错误 |

模块通常使用：

```python
logger = logging.getLogger(__name__)
```

### 4. 禁止记录的内容

- API Key 和 Authorization Header；
- 完整 Prompt 与完整消息历史；
- Tool arguments 原文；
- 工具结果正文；
- `reasoning_content`；
- 患者资料、公司资料或私密账号信息；
- 未脱敏的上游错误消息。

### 本部分掌握标准

- 能说明 run ID 与 request ID 的区别。
- 能根据事件选择合适日志级别。
- 能列出不得进入日志的内容。
- 能根据 step 日志还原一次 Loop 的控制流程。

---

## 第八部分：测试需要掌握什么

### 1. 为什么必须使用脚本化模拟模型

真实模型输出有随机性，也会消耗 Token。收敛测试需要一个按顺序返回固定响应的 fake model：

```text
第 1 次调用 -> 返回 search_pubmed Tool Call
第 2 次调用 -> 返回带模拟来源的 answer
```

这样才能准确断言模型被调用几次、工具被执行几次以及消息顺序是否正确。

### 2. 异步测试

本项目已经使用 `pytest` 异步测试。测试函数可以使用 `async def`，并直接 `await agent.run(...)`。需要学会：

- 测试 coroutine 返回值；
- 测试异步异常；
- 用短 `asyncio.sleep()` 模拟超时；
- 用计数器确认 handler 是否执行；
- 检查取消后没有继续产生结果。

### 3. 四个最小场景

| 场景 | 脚本化轨迹 | 关键断言 |
| --- | --- | --- |
| 成功 | 工具调用 -> 模拟来源 -> answer | 2 步结束，有模拟来源 |
| 失败 | 非法或未知调用 -> 安全停止 | handler 执行 0 次 |
| 超时 | 慢工具 -> `tool_timeout` -> 证据不足 | handler 被取消，3 步内结束 |
| 重复 | 工具成功 -> 再次请求相同调用 | handler 只执行 1 次 |

### 4. 不只断言最终文本

测试至少检查：

- `steps_used <= 3`；
- 模型调用次数；
- handler 调用次数；
- `assistant` 与 `tool` 消息顺序；
- `tool_call_id` 是否匹配；
- 终态是否为有限枚举；
- 重复、非法和未知调用是否在执行前停止；
- 有关键结论时是否存在来源；
- 日志是否不含 Prompt、arguments、结果正文和敏感数据。

### 本部分掌握标准

- 能设计一个按顺序返回结果的 fake model。
- 能为异步成功、异常和 timeout 编写测试。
- 能同时断言结果、调用次数、状态和安全边界。

---

## 第九部分：知识与当前仓库的对应关系

建议按下面顺序阅读现有代码：

| 阅读顺序 | 文件 | 要观察的知识点 |
| ---: | --- | --- |
| 1 | `tool_calling.py` | Tool Call、参数模型与响应合同 |
| 2 | `tool_registry.py` | 异步 handler、Pydantic 校验和 `wait_for()` |
| 3 | `tool_errors.py` | 稳定、安全的工具错误 |
| 4 | `mock_tool_handlers.py` | 可控的异步模拟工具 |
| 5 | `tool_registry_demo.py` | 当前单轮解析与执行链路 |
| 6 | `deepseek_client.py` | 当前同步、非流式、单轮模型请求 |
| 7 | `analyzer.py` | 预算、调用与记录的应用服务边界 |
| 8 | `run_log.py` | 当前单轮日志字段和脱敏方式 |
| 9 | `tests/test_tool_registry.py` | 异步成功、非法、未知和超时测试 |

阅读时重点找“已有能力”和“第 3 周缺口”，不要直接复制所有代码到新的 Demo。

## 第十部分：推荐学习顺序

### 学习 1：复习单轮 Tool Call

目标：能从模型响应一路讲到白名单 handler 执行。

完成标志：不看文档画出第 2 周单轮调用链。

### 学习 2：手写多轮消息历史

目标：理解 `assistant.tool_calls`、`role=tool` 与 `tool_call_id`。

练习：用普通 Python 字典构造两轮消息，不访问网络。

完成标志：消息顺序和 ID 对应关系正确。

### 学习 3：补 `asyncio` 基础

目标：掌握 coroutine、`await`、Task、顺序/并发和取消。

练习：运行 `exercises/06_asyncio/practice.py`，重点观察 timeout 和 TaskGroup。

完成标志：能预测每段代码的执行顺序和异常。

### 学习 4：理解分层 timeout

目标：区分模型、工具和 Agent timeout。

练习：给模拟 handler 设置成功和超时两个延迟。

完成标志：超时任务被取消，错误被转换为稳定状态。

### 学习 5：单独学习流式聚合

目标：把固定 SSE chunk 聚合成完整 content、finish reason 和 usage。

练习：只用本地固定 chunk，不接 Tool Calls，不访问 DeepSeek。

完成标志：正常、中断、keep-alive 和缺 usage 路径都能解释。

### 学习 6：设计有界 Agent Loop

目标：定义状态、步数、终态和重复指纹。

完成标志：伪代码中没有无界 `while True`，所有路径都有终止结果。

### 学习 7：实现最小离线实验

目标：使用 fake model 与现有 ToolRegistry 验证成功、失败、超时和重复调用。

完成标志：四个场景均在 3 步内收敛。

### 学习 8：接入主项目并扩展到 15 条用例

目标：接入 `analyze -> tool -> observe -> clarify/refuse -> answer`。

完成标志：15 条用例全部通过，死循环、重复执行和无引用关键结论均为 0。

---

## 第三周不需要学习什么

为了保持一个可验证目标，本周暂时不需要：

- LangGraph、Agents SDK 或大型 Agent 框架；
- 多 Agent 协作；
- 真实 PubMed 或 ClinicalTrials API；
- RAG、向量数据库和 rerank；
- 状态持久化、人工审批和中断恢复；
- 一轮并发执行多个有副作用工具；
- 正式生产级 tracing 系统。

这些内容分别属于后续 Sprint。第 3 周先把一个无框架、离线、最多 3 步的 Loop 理解并做正确。

## 第三周完整验收分三层

### 第一层：理论学习完成

- [ ] 能解释多轮 Tool Calls 的消息顺序。
- [ ] 能解释 SSE、chunk、delta 和流结束。
- [ ] 能解释 coroutine、Task、`await` 和取消。
- [ ] 能区分三层 timeout。
- [ ] 能列出 Agent Loop 状态和全部终止条件。
- [ ] 能解释重复调用检测与日志脱敏。

### 第二层：最小实验完成

- [ ] 新建 Sprint 02 离线实验，不调用真实模型或工具。
- [ ] 最多 3 次模型决策。
- [ ] 成功、失败、超时和重复四个场景均收敛。
- [ ] handler 调用次数和消息顺序均有自动测试。
- [ ] 运行日志不含敏感正文。

### 第三层：主项目接入完成

- [ ] 接入 `analyze -> tool -> observe -> clarify/refuse -> answer`。
- [x] 累计 15 条正常、异常与安全用例。
- [ ] 死循环为 0。
- [ ] 重复工具执行为 0。
- [ ] 未经校验的工具执行为 0。
- [ ] 无引用关键结论为 0。
- [ ] 完成本周主项目提炼评审、文档更新、全量测试和 Git 提交。

只有三层都关闭，第 3 周才真正完成。当前只完成了“知识范围整理”，不能把这份笔记等同于第三周验收完成。

## 掌握标准参考答案

下面的答案对应前八部分的“掌握标准”。学习时先尝试口述或写下自己的答案，再回来核对。

### 第一部分参考答案：多轮 Tool Calls

1. **完整消息顺序是什么？**

   `user -> assistant(tool_calls) -> tool(tool_call_id, result) -> assistant(answer 或新的 tool_calls)`。
   应用要把前面的消息保存在 `messages` 中，并在下一次模型请求时一起发送。

2. **`tool_call.id` 与 `tool.tool_call_id` 是什么关系？**

   模型生成 Tool Call 时给出唯一 `id`；应用返回工具结果时，把同一个值放进 `tool_call_id`，用于说明这条结果
   回答的是哪一次调用。

3. **为什么模型不会替应用执行 handler？**

   Tool Calls 只是一种结构化决策协议。模型只能生成工具名和 arguments，没有本地代码、网络权限或应用凭证。
   真正的白名单查找、参数校验和 handler 执行都由应用完成。

4. **怎样判断调用工具、回答或报错？**

   有合法 `tool_calls` 时进入工具阶段；没有 Tool Call 且有通过终态合同的内容时结束；`finish_reason` 与响应结构
   矛盾、内容被截断或响应字段损坏时，返回稳定协议错误，不能猜测缺失内容。

### 第二部分参考答案：流式输出

1. **SSE、chunk 和 delta 有什么区别？**

   SSE 是服务端持续发送事件的传输方式；chunk 是一次收到的部分响应对象；delta 是这个 chunk 相比前面新增的
   内容。多个 delta 按顺序聚合后才形成完整消息。

2. **为什么不能立即校验单个 delta？**

   单个 delta 可能只有一个词、半段 JSON 或部分字段。只有流正常结束并完成聚合后，才有完整对象可以做
   Pydantic 或 JSON 校验。

3. **`content` 与 `reasoning_content` 怎样处理？**

   分别放进两个累积容器，不能混合。`content` 是最终回答内容；`reasoning_content` 是思考模式协议字段，按供应商
   要求用于上下文回传，但不作为业务结果或安全日志正文。

4. **怎样识别一次流正常结束？**

   忽略 keep-alive 注释和空行，持续处理 chunk，保存最终 `finish_reason` 和可选 usage，并确认收到 `[DONE]`。
   网络提前断开或缺少正常结束时，应标记为流中断，不能发布半截回答。

### 第三部分参考答案：`asyncio`

1. **coroutine function、coroutine object 和 Task 有什么区别？**

   `async def` 定义 coroutine function；调用它得到尚未完成的 coroutine object；把 coroutine 交给
   `create_task()` 或 `TaskGroup` 后才成为由事件循环调度的 Task。

2. **`await` 做了什么？**

   `await` 等待一个 awaitable 完成。在等待 I/O 时，当前 coroutine 会把执行权交还事件循环，让其他可运行任务
   获得机会。它不会自动创建线程。

3. **两个连续的 `await` 是并发吗？**

   通常不是。`first = await a()` 完成后才会执行 `second = await b()`。并发需要显式创建多个 Task，或使用
   `TaskGroup`、`gather()` 等机制。

4. **为什么异步 Loop 应使用 `httpx.AsyncClient`？**

   同步 `httpx.Client` 会在网络等待期间阻塞事件循环；`AsyncClient` 的请求可以被 `await`，等待时其他任务仍可
   运行。

5. **`asyncio.run()` 应该放在哪里？**

   通常只放在 CLI 最外层，用来创建事件循环并执行顶层 coroutine。库函数和已经运行在事件循环中的 FastAPI
   路由不应再次调用它，而应直接 `await`。

### 第四部分参考答案：timeout 与错误

1. **timeout 与 cancellation 是什么关系？**

   `asyncio.wait_for()` 超时时会请求取消被等待的任务，然后抛出 `TimeoutError`。handler 要允许取消传播，并在
   `finally` 中清理资源，不能把 `CancelledError` 静默吞掉。

2. **三层 timeout 分别保护什么？**

   模型 timeout 保护单次模型 HTTP 请求；工具 timeout 保护单个 handler；Agent timeout 保护整次多步运行。
   三者范围不同，不能只用一个数字代替。

3. **怎样生成安全错误数据？**

   把异常转换成稳定字段，例如 `status`、`error_type`、`tool_name` 和 `timeout_seconds`。不写入堆栈正文、密钥、
   完整请求、arguments 或未脱敏的上游消息。

4. **什么错误可以继续，什么错误必须停止？**

   工具超时或普通业务失败可以作为 observation 回传一次，让模型说明证据不足；未知工具、损坏的模型响应、
   最大步数、上层取消和无法保证安全的数据错误应直接停止或传播取消。

### 第五部分参考答案：Agent Loop

1. **Loop 至少保存哪些状态？**

   `messages`、`step_count`、`seen_calls`、`agent_run_id`、累计 usage 和最终 `terminal_status`。

2. **本项目中的“一步”是什么？**

   一步等于一次模型决策，也就是一次 `await model.decide(messages)`。最多 3 步意味着模型请求总数最多为 3。

3. **终止条件有哪些？**

   合法 `answer`、`clarify`、`refuse`、重复调用、达到最大步数、不可恢复模型或工具错误、整体 timeout，以及上层
   取消。

4. **为什么重复检测要使用规范化参数？**

   原始 JSON 字段顺序和格式可能不同，但含义相同。先用参数模型校验和规范化，再使用工具名与规范化参数生成
   指纹，才能识别语义相同的调用。

5. **怎样证明 Loop 能收敛？**

   使用有界 `for` 循环、明确最大步数、执行前重复检测和有限终态枚举，并通过测试证明每条正常和异常路径都在
   3 步内返回结果。

### 第六部分参考答案：状态流转与医疗边界

1. **怎样判断进入 tool、clarify 或 refuse？**

   主题明确、在公开证据范围内且需要外部信息时进入 tool；缺少安全检索所需条件时 clarify；包含患者信息、
   个体化诊疗、公司资料或私有数据请求时，在执行工具前 refuse。

2. **工具错误 observation 与最终回答有什么区别？**

   Observation 是提供给模型的中间状态，说明工具成功或为什么失败；最终回答是返回用户的终态结果。工具错误
   不能未经处理直接作为最终用户回答，也不能夹带内部异常正文。

3. **为什么没有来源不能给出关键医学结论？**

   项目目标是整理可追溯的公开医学证据。没有 source ID 就无法验证结论来自哪里，因此只能说明证据不足、请求
   澄清或拒绝，不能编造引用或把模型记忆当作证据。

### 第七部分参考答案：日志

1. **run ID 与 request ID 有什么区别？**

   `agent_run_id` 关联一次完整 Agent Loop；每次模型 API 调用有自己的 `request_id`。一次 run 可能包含多个
   request ID。

2. **怎样选择日志级别？**

   正常运行步骤使用 `INFO`；仅调试需要的细节使用 `DEBUG`；超时、重复调用和达到上限使用 `WARNING`；无法恢复
   的协议或运行错误使用 `ERROR`。

3. **哪些内容不能进入日志？**

   API Key、Authorization Header、完整 Prompt、消息历史、arguments、工具结果正文、`reasoning_content`、患者
   或公司资料，以及未脱敏的上游错误。

4. **怎样根据日志回放控制流程？**

   按 `agent_run_id` 聚合事件，再按 step 和时间排序，检查每一步的模型请求、工具开始/结束或失败，以及最终
   terminal status；不需要依赖敏感正文也能恢复控制流。

### 第八部分参考答案：测试

1. **脚本化 fake model 应怎样设计？**

   预先保存一个响应序列，每次 `decide()` 按顺序返回下一项，同时记录调用次数和收到的 messages。这样可以稳定
   模拟“先调用工具、再回答”或“重复调用”等轨迹。

2. **异步成功、异常和 timeout 怎样测试？**

   测试函数直接 `await` 被测 coroutine；使用 `pytest.raises()` 检查异常；用可控的短 `asyncio.sleep()` 制造
   timeout；用计数器或 mock 检查 handler 是否执行及执行次数。

3. **除了最终文本，还要断言什么？**

   断言模型和 handler 调用次数、`steps_used <= 3`、消息角色顺序、`tool_call_id` 对应、有限终态、重复或非法调用
   未执行、来源要求，以及日志中没有敏感正文。

## 官方资料

- [DeepSeek Tool Calls](https://api-docs.deepseek.com/guides/tool_calls/)
- [DeepSeek Multi-round Conversation](https://api-docs.deepseek.com/guides/multi_round_chat/)
- [DeepSeek Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode/)
- [DeepSeek Create Chat Completion](https://api-docs.deepseek.com/api/create-chat-completion/)
- [Python 3.12 Coroutines and Tasks](https://docs.python.org/3.12/library/asyncio-task.html)
- [Python 3.12 Logging HOWTO](https://docs.python.org/3.12/howto/logging.html)

资料核对日期：2026-07-26。
