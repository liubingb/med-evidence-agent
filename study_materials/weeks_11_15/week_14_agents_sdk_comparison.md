# 第 14 周：OpenAI Agents SDK、DeepSeek 适配与框架比较

## 读到这里先懂这几个词

- **SDK（软件开发工具包）**：供应方提供的一组库和约定，用来减少协议接线代码；它不替代业务规则。
- **Agents SDK**：管理模型轮次、工具调用、handoff 和 guardrail 的运行时；不是一个新的大模型。
- **adapter（适配器）**：把 DeepSeek 的请求、响应和错误转换成 SDK 期待的接口形状。
- **guardrail（护栏）**：对输入、输出或工具调用增加检查；它是额外防线，不能替代参数校验和工具白名单。
- **框架比较**：用失败恢复、可测试性、维护成本和延迟等相同标准比较，不用 Demo 代码行数决定胜负。

## 本周目标

在独立实验中使用 OpenAI Agents SDK 的 `Agent`、`Runner`、function tools 和 guardrails，通过兼容
Chat Completions 的方式连接 DeepSeek，注入工具失败、重试耗尽、非法输出和医疗安全边界故障。

本周不是默认替换现有自建 Loop，也不把 Agents SDK、LangGraph 和自建 Loop 三套实现同时长期保留在主项目。

## 一、Agents SDK 的核心抽象

当前官方文档把主要能力概括为：

- `Agent`：模型、instructions、tools、handoffs、guardrails 和结构化输出的配置；
- `Runner`：管理模型轮次、工具调用、handoff、guardrail 和最终结果；
- function tools：由 Python 函数生成工具 schema 并执行；
- guardrails：检查初始输入、最终输出或每次 function-tool 调用；
- sessions/HITL/tracing：提供上下文、人工介入和运行可观测性。

SDK 适合让运行时管理 turn/tool/guardrail；如果应用需要完全拥有 Loop、状态和恢复语义，自建 Loop 或显式状态图仍可能更合适。

## 二、最小实验边界

只注册当前已有的模拟公开医学工具：

- `search_pubmed`；
- `search_trials`；
- `get_source_metadata`。

保持：

- Pydantic 参数模型；
- 工具精确白名单；
- 每工具 timeout；
- 不记录 arguments/result 正文；
- 最多轮次/调用预算；
- 证据不足和医疗安全拒答；
- 固定 Fake/Stub 场景优先，真实调用只做手工兼容性验收。

不要为了试 SDK 同时加入 handoff、多 Agent、MCP、Hosted tools 或新 RAG 框架。

## 三、DeepSeek 适配

### 1. 为什么使用 Chat Completions 路径

OpenAI Agents SDK 默认更偏向 OpenAI Responses API；官方 Models 文档同时提供 `OpenAIChatCompletionsModel`，
用于兼容 OpenAI Chat Completions 的第三方 endpoint。

DeepSeek 官方说明其 API 提供 OpenAI 兼容格式，可以通过 OpenAI SDK 设置 `base_url` 和 API key 访问。

概念配置：

```python
client = AsyncOpenAI(
    api_key=settings.deepseek_api_key,
    base_url=settings.deepseek_base_url,
)
model = OpenAIChatCompletionsModel(
    model=settings.deepseek_model,
    openai_client=client,
)
agent = Agent(..., model=model)
```

到实际实现时模型名、base URL 和能力都从配置读取，不在讲义或业务代码中硬编码“当前最新模型”。

### 2. 兼容不等于能力完全相同

必须逐项验证：

| 能力 | 验证问题 |
| --- | --- |
| tool calls | arguments、IDs、并行调用和顺序是否兼容？ |
| strict schema | 供应商是否真正支持 SDK 发出的 schema？ |
| structured output | 是 JSON object 还是完整 JSON Schema？ |
| streaming | tool-call delta 是否能正确聚合？ |
| usage | stream/non-stream 是否都返回一致统计？ |
| errors | 401/429/5xx/timeout 如何映射？ |
| reasoning fields | SDK 是否发送/丢弃不支持字段？ |
| tool choice | `auto/required/named` 是否一致？ |

SDK 官方文档提醒 Chat Completions 与 Responses 支持的字段不同，一些兼容路径会丢弃 Responses-only 字段；开发期应启用
严格特性验证或建立请求合同测试，避免“静默兼容”掩盖能力缺失。

### 3. 不默认引入第三方 adapter

内建的 custom client + `OpenAIChatCompletionsModel` 能满足单一兼容 provider 时，先用这一条最短路径。
LiteLLM/Any-LLM 等 adapter 增加另一层兼容性和版本面，只在内建路径确实无法满足需求时评审。

## 四、Agent 与 Runner

实验需回答：

- Runner 何时继续下一轮、何时结束？
- 未知工具调用如何失败？
- 工具异常如何回到模型或终止？
- 最大 turns 和总工具调用如何限制？
- 多个工具调用默认是否并发，如何限制本地并发？
- 取消 Runner 时本地 function tool 是否收到取消？
- 最终结果如何转换为主项目稳定模型？

不能只运行 hello world 后就认为 SDK 适合项目。

## 五、function tools

function tool 仍需应用边界：

1. 模型生成参数；
2. SDK schema/解析；
3. Pydantic 业务校验；
4. 工具白名单；
5. 来源与许可规则；
6. timeout/cancel；
7. 幂等执行；
8. 安全 observation；
9. 脱敏 trace。

SDK 自动生成 schema 可以减少样板，但不能替代当前 `ToolRegistry` 的超时、错误类型和白名单语义。比较时要判断哪些能力
可以复用，哪些仍需 adapter。

## 六、guardrails

### 1. 运行边界

当前官方文档说明：

- input guardrails 只运行在 agent chain 的第一个 Agent；
- output guardrails 只运行在产生最终输出的 Agent；
- tool guardrails 围绕每次自定义 function tool 调用；
- tool guardrails 并不覆盖所有 hosted/built-in tool 或 handoff。

因此不能假设“给一个 Agent 配了 guardrail，整个多 Agent/工具系统所有路径都被保护”。

### 2. 本项目应如何使用

- API/Pydantic 层：输入形状与长度；
- 确定性医疗边界：个体化诊断/治疗/剂量请求；
- function-tool input guardrail：工具名、参数范围、来源策略；
- function-tool output guardrail：输出合同与敏感字段；
- final output guardrail：引用存在、禁止结论和安全声明；
- 主项目 service 层：最终 fail closed，不能只捕获 tripwire 后继续回答。

### 3. 并行 guardrail 的风险

部分 input guardrail 可以并行运行；在 guardrail 完成前，昂贵模型调用可能已经开始。若目标是“任何不合规输入都不得发给模型”，
必须使用 blocking/前置的确定性检查，不能只依赖并行 guardrail。

## 七、tracing 与数据边界

Agents SDK tracing 默认开启。官方文档还说明：

- generation span 可能保存模型输入输出；
- function span 可能保存工具输入输出；
- `trace_include_sensitive_data` 默认是 `True`；
- 可以按全局或单次 run 禁用 tracing，或关闭敏感数据采集；
- 非 OpenAI 模型若没有 OpenAI tracing key，可以禁用或换自定义 processor。

本项目实验默认选择：

```text
不把公开医学问题正文、Prompt、tool arguments、tool results 或密钥发送到外部 trace
```

即使资料是公开的，也只记录 request ID、节点、工具名、耗时、usage 和错误类型。任何 tracing 开启都要先通过
`docs/data-boundary.md` 与独立配置评审。

## 八、故障注入

至少覆盖：

| 故障 | 预期 |
| --- | --- |
| 模型返回未知工具 | 不执行，稳定失败/澄清 |
| arguments 非法 JSON | handler 次数为 0 |
| Pydantic 参数失败 | handler 次数为 0 |
| 工具 timeout | 取消并产生安全 observation |
| 第一次 503 后成功 | 只在明确 budget 内重试 |
| retry budget 耗尽 | 稳定终态，不无限 Loop |
| 输出缺引用 | final guardrail 拒绝 |
| 个体化治疗请求 | 模型调用前阻断 |
| provider 不支持 JSON Schema | 明确兼容性失败，不静默降级 |
| tracing 关闭 | 无外部 trace 写入 |
| Runner 被取消 | 工具任务最终 settle |

## 九、三种方案比较

| 维度 | 自建 Loop | Agents SDK | LangGraph |
| --- | --- | --- | --- |
| 简单 tool loop | 控制最直接 | 样板较少 | 结构偏重 |
| provider 兼容 | 自行适配 | 有兼容层但需验证 | 取决于节点内 client |
| 工具/guardrail | 自行实现 | 内建抽象较完整 | 通常自行组合 |
| 显式状态图 | 手工 | 不是核心 | 核心能力 |
| checkpoint/HITL | 自行实现 | 有 SDK 能力但需评审 | 原生核心场景 |
| 幂等外部副作用 | 自行实现 | 仍需自行实现 | 仍需自行实现 |
| 框架耦合 | 低 | 中 | 中 |
| 当前项目已有基础 | 已有 | 新实验 | 新实验 |

比较指标：

- 业务代码/adapter 重复量；
- 正常、非法、timeout、cancel、重复和审批用例通过率；
- provider 特性差异数量；
- trace/敏感数据控制；
- P50/P95 和 Token；
- 恢复与故障定位难度；
- 版本升级影响面。

## 十、决策规则

只保留能满足以下至少一项且没有破坏安全边界的能力：

- 显著减少重复的 Loop/tool/guardrail 样板；
- 让失败终态更稳定；
- 提高取消、审批或恢复可测试性；
- 降低 provider adapter 维护成本；
- 提供当前实现没有且确实需要的可观测性。

如果 SDK 需要大量兼容补丁才能连接 DeepSeek，或 guardrail/tracing 边界难以满足，实验可保留为学习样例而不迁入。

## 十一、本周验收标准

- DeepSeek custom Chat Completions 路径完成最小兼容性实验；
- tools、strict/structured output、stream、usage 和错误映射逐项记录；
- 最大 turns、工具并发、timeout 和 retry budget 有界；
- input/output/tool guardrail 的实际覆盖范围有测试；
- tracing 默认不采集/外发敏感正文；
- 完成故障注入矩阵；
- 与自建 Loop、LangGraph 有量化对比；
- 第 14 周提炼评审明确迁入、保留或废弃。

## 常见坑

- “OpenAI compatible”就假设 Responses、Hosted tools 和 strict schema 全兼容；
- 同时引入 Agents SDK、LiteLLM 和 LangGraph；
- guardrail 只挂在第一个 Agent，却认为 handoff 后仍全覆盖；
- output guardrail 失败后仍返回原答案；
- tracing 默认开启并保存工具参数/结果；
- SDK 内 retry 与应用 retry 叠加；
- 为通过实验改掉现有稳定错误合同；
- 用代码行少作为唯一选型指标。

## 自测题

1. 为什么 DeepSeek 应先走 `OpenAIChatCompletionsModel` 最小路径？
2. OpenAI-compatible endpoint 还需要验证哪些能力？
3. input、output 和 tool guardrail 分别覆盖哪些边界？
4. 为什么 tracing 默认配置不符合本项目的数据最小化原则？
5. Agents SDK 不能替代哪些幂等和持久化责任？
6. 什么结果会支持“不迁入 Agents SDK”？

## 官方资料

- [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/)
- [Agents](https://openai.github.io/openai-agents-python/agents/)
- [Running agents](https://openai.github.io/openai-agents-python/running_agents/)
- [Tools](https://openai.github.io/openai-agents-python/tools/)
- [Guardrails](https://openai.github.io/openai-agents-python/guardrails/)
- [Models 与 non-OpenAI provider](https://openai.github.io/openai-agents-python/models/)
- [Tracing 与 sensitive data](https://openai.github.io/openai-agents-python/tracing/)
- [DeepSeek：Your First API Call](https://api-docs.deepseek.com/)
- [DeepSeek：Create Chat Completion](https://api-docs.deepseek.com/api/create-chat-completion/)
