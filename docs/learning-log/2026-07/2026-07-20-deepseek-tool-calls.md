> 返回 [2026 年 7 月学习记录索引](README.md)。

# 2026-07-20｜DeepSeek Tool Calls、strict mode 与 `tool_choice`

状态：已完成官方资料阅读、三工具离线 Demo 和真实 DeepSeek 单轮 Tool Call 验收；真实外部检索与多轮 Agent Loop 尚未实现。

## 本次唯一学习目标

理解并写清一个最小 `search_pubmed` Tool Call 的协议：应用如何向模型声明工具、模型如何返回调用意图、应用必须怎样校验参数，以及为什么“模型返回了工具调用”不等于“工具已经执行”。

本主题只实现 `search_pubmed` 的请求声明和本地参数校验，不执行该工具、不访问 PubMed、不同时设计三个工具，也不开始第 3 周的多轮 Agent Loop。

## 阅读资料

- [Tool Calls](https://api-docs.deepseek.com/guides/tool_calls/)：非思考模式的基本调用流程、strict mode 的启用条件和支持的 JSON Schema 子集。
- [Create Chat Completion](https://api-docs.deepseek.com/api/create-chat-completion/)：`tools`、`tool_choice`、`tool_calls`、`finish_reason` 和 `tool` 消息的完整字段定义。
- [Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode/)：思考模式发生工具调用时，后续请求必须回传 `reasoning_content`。这是第 3 周多轮循环的知识，本周只记录边界，不实现。

资料核对日期：2026-07-20。

## 先建立正确心智模型

Tool Calls 是“模型提出结构化调用意图，应用决定是否执行”的协议，不是模型直接运行 Python 函数。

```text
应用声明 tools 与参数 Schema
  ↓
模型返回 tool_calls：工具名 + JSON 参数字符串
  ↓
应用校验工具名、参数、权限和安全边界
  ↓
应用执行真实或模拟工具
  ↓
应用用 role=tool + tool_call_id 回传结果
  ↓
模型基于工具结果生成后续内容
```

官方示例也明确指出，工具函数必须由调用方提供；模型只生成调用请求。这个边界意味着 `arguments` 永远是不可信输入，不能直接解包后执行。

## Tool Calls 与当前 JSON Output 的区别

| 对比项 | 当前 JSON Output | 第 2 周 Tool Calls |
| --- | --- | --- |
| 目的 | 把主题解析成 `EvidenceQuery` | 让模型选择受控工具并生成工具参数 |
| 请求字段 | `response_format={"type": "json_object"}` | `tools=[...]`，可配合 `tool_choice` |
| 主要响应位置 | `choices[0].message.content` | `choices[0].message.tool_calls` |
| 输出形态 | JSON 文本 | 工具名与 `arguments` JSON 字符串 |
| 谁执行动作 | 没有工具动作 | 应用在校验后执行，模型不执行 |
| 当前仓库状态 | 已实现并有 Pydantic 测试 | 单工具请求结构和参数校验已实现；工具执行尚未实现 |

JSON Output 和 Tool Calls 都使用 JSON，但合同不同：前者约束模型正文，后者描述一个待审批、待校验、待执行的动作。

## 最小请求结构

下面只描述一个 `search_pubmed` 工具，并强制模型选择它。该结构已用于首个离线实验：只构造和断言 payload，不发送 HTTP 请求。

```json
{
  "model": "deepseek-v4-flash",
  "messages": [
    {
      "role": "user",
      "content": "查找 2 型糖尿病运动干预的公开论文摘要"
    }
  ],
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "search_pubmed",
        "description": "Search public PubMed records for a research topic; do not provide diagnosis or treatment advice.",
        "strict": true,
        "parameters": {
          "type": "object",
          "properties": {
            "query": {
              "type": "string",
              "description": "Public medical literature search query without personal health information."
            },
            "limit": {
              "type": "integer",
              "description": "Maximum number of records to request.",
              "minimum": 1,
              "maximum": 10
            }
          },
          "required": ["query", "limit"],
          "additionalProperties": false
        }
      }
    }
  ],
  "tool_choice": {
    "type": "function",
    "function": {
      "name": "search_pubmed"
    }
  },
  "max_tokens": 256
}
```

注意：DeepSeek strict mode 目前是 Beta，真实请求需要使用 `https://api.deepseek.com/beta`。下一次离线实验不访问该地址，也不消耗 Token。

## `tool_choice` 应怎样理解

| 值 | 模型可以做什么 | 适合场景 |
| --- | --- | --- |
| `none` | 不调用工具，只生成普通消息 | 明确禁止工具、做对照测试 |
| `auto` | 自己选择普通回复或一个/多个工具调用 | 工具路由已可靠后的一般运行模式 |
| `required` | 必须调用一个或多个已声明工具 | 验证模型能否生成工具调用，但不保证选中某个具体工具 |
| 指定函数对象 | 必须调用给定名称的函数 | 单工具离线实验和确定性测试 |

没有提供 `tools` 时默认是 `none`；提供 `tools` 时默认是 `auto`。为了让第一个实验只验证请求结构而不混入“模型会选哪个工具”的不确定性，应显式指定 `search_pubmed`，而不是先用 `auto`。

## 响应结构与应用责任

典型的模型响应片段如下：

```json
{
  "choices": [
    {
      "finish_reason": "tool_calls",
      "message": {
        "role": "assistant",
        "content": null,
        "tool_calls": [
          {
            "id": "call_example_001",
            "type": "function",
            "function": {
              "name": "search_pubmed",
              "arguments": "{\"query\":\"type 2 diabetes exercise\",\"limit\":5}"
            }
          }
        ]
      }
    }
  ]
}
```

应用收到响应后至少要完成以下检查：

1. `finish_reason` 和 `message.tool_calls` 的组合是否合理。
2. 每个 `tool_call.id` 是否存在，后续 `role=tool` 消息必须使用同一个 `tool_call_id`。
3. `function.name` 是否在本地工具注册表的白名单内，不能按模型输出动态导入或反射调用。
4. `function.arguments` 是否能解析为 JSON 对象。
5. 参数是否通过本地 Pydantic 模型校验；额外字段、越界数量和空查询必须拒绝。
6. 参数是否触碰患者信息、公司资料、个体化诊疗或其他数据边界。
7. 工具是否设置超时、结果数量上限和安全错误映射。

只有全部通过后才允许执行。未知工具或非法参数应成为可观测的受控错误，不应退化为任意代码执行。

## strict mode 能保证什么

strict mode 让模型生成的工具参数遵守声明的 JSON Schema，并让服务端先校验工具 Schema。当前官方约束包括：

- 真实调用使用 Beta base URL。
- `tools` 中所有函数都必须设置 `strict: true`。
- 支持的主要类型包括 `object`、`string`、`number`、`integer`、`boolean`、`array`、`enum` 和 `anyOf`。
- 每个 `object` 的全部属性都必须列入 `required`。
- 每个 `object` 都必须设置 `additionalProperties: false`。
- 字符串不支持 `minLength`、`maxLength`；数组不支持 `minItems`、`maxItems`。

strict mode 解决的是参数“格式符合 Schema”，不是以下问题：

- 工具名是否获准执行。
- 查询内容是否包含敏感数据或越过医疗输出边界。
- 参数在业务语义上是否合理。
- 工具是否超时、限流、返回恶意内容或访问了非公开来源。
- 一次调用是否应该执行以及是否会产生副作用。

所以 strict mode 不能替代本地 Pydantic 校验、工具白名单、安全检查、超时和错误处理。

## 与当前仓库代码的直接关系

当前运行时的 `DeepSeekClient._build_payload()` 仍使用 `response_format` 和 `EvidenceQuery` JSON Schema，响应解析也只读取 `choices[0].message.content`。`tool_calling.py` 离线构造 `tools` 与指定函数 `tool_choice`，`tool_registry.py` 则能按白名单名称校验参数并执行一个异步模拟 handler；两者都没有接入 DeepSeek Client。仓库目前仍没有 `tool_calls` 响应解析、执行超时、真实公开资料工具或 `role=tool` 消息处理。

现有 `EvidenceQuery` 使用了这些 Pydantic 约束：

- `research_topic`：`min_length=3`、`max_length=200`。
- `search_keywords`：`min_length=1`、`max_length=8`。
- `extra="forbid"`：生成 `additionalProperties: false`。

其中长度限制会生成 strict mode 当前不支持的 `minLength`、`maxLength`、`minItems`、`maxItems`。因此后续不能把现有 Pydantic Schema 不经检查地原样作为 strict 工具参数 Schema。

更稳妥的分层是：

- 传给 DeepSeek 的 strict Schema 只使用服务端支持的关键字，负责传输格式。
- 本地 Pydantic 参数模型保留更强的长度、范围、规范化和额外字段校验，负责业务合同。
- 用测试确保两层字段名、必填项和基础类型一致，避免各自演进后漂移。

## 首个最小离线实验验收结果（2026-07-22）

本次仍然只做一个工具，不执行网络请求。验收结果：

- [x] 构造包含 `search_pubmed`、`strict: true` 和指定函数 `tool_choice` 的 payload。
- [x] 工具参数顶层为 `object`，所有属性进入 `required`，并设置 `additionalProperties: false`。
- [x] 传输 Schema 不包含 DeepSeek strict mode 不支持的长度关键字。
- [x] 本地参数模型拒绝空 `query`、`limit=0`、`limit=11`、缺字段和额外字段。
- [x] 非法 JSON 在任何工具执行前被 Pydantic 拒绝。
- [x] CLI 使用固定公开主题，明确输出 `network_request_sent: false`，不消耗 Token、不写入真实调用账本。
- [x] 新增 18 个测试；全量回归为 43 passed。
- [ ] 未知工具名需要工具注册表才能输入和分发，留给下一目标，不在请求构造器中伪造该能力。

阶段性提炼结论：请求结构和参数校验可复用且符合安全边界，已迁入 `src/med_evidence_agent/tool_calling.py` 并有主项目测试；薄 CLI 保留在 `labs/sprint_01/` 作为学习样例。此时仍不需要实现 PubMed 网络访问。

## 最小工具注册表实验结果（2026-07-23）

第二个离线实验把“模型式工具名 + JSON 参数”交给本地注册表，但仍不调用模型或外部服务：

- [x] 使用冻结、带 `slots` 的 `dataclass` 保存工具名称、Pydantic 参数模型和异步 handler。
- [x] 注册表按精确名称查找白名单，禁止空名称和静默覆盖同名工具。
- [x] 合法参数通过 `SearchPubMedArgs` 后才进入模拟 handler。
- [x] 非法 JSON、越界参数和额外字段不会调用 handler，统一返回 `invalid_tool_arguments`。
- [x] `delete_database` 等未知名称在参数解析前被拒绝，统一返回 `unknown_tool`。
- [x] 模拟 handler 只返回 `PMID-DEMO-*` 自编记录，并明确标记 `is_mock: true`。
- [x] 新增 9 个测试；全量回归为 52 passed，Ruff 与格式检查通过。

阶段性提炼结论：通用注册表与安全错误迁入 `src/med_evidence_agent/`；模拟 handler 和 CLI 留在 `labs/sprint_01/`，避免把学习样例当成真实检索能力。下一步只给单工具注册表增加超时保护，不提前加入其他工具。

## 第二周离线 Demo 最终验收（2026-07-23）

在前两个实验基础上完成剩余离线闭环：

- [x] 增加 `search_trials` 和 `get_source_metadata` 参数模型及 strict 工具定义。
- [x] 构造同时声明三个工具、使用 `tool_choice="auto"` 的离线请求体。
- [x] 使用 Pydantic 校验并提取非流式响应中的第一个 `tool_calls` 项。
- [x] 固定模拟模型响应验证论文→`search_pubmed`、试验→`search_trials`、已知来源 ID→`get_source_metadata`。
- [x] `ToolDefinition` 增加正数超时配置，注册表使用 `asyncio.wait_for()` 取消慢 handler。
- [x] CLI 覆盖 `paper`、`trial`、`metadata`、`invalid`、`unknown` 和 `timeout` 六个场景。
- [x] 新增 12 个最终阶段测试；全量回归为 64 passed，Ruff、格式和 Diff 检查通过。
- [x] 所有工具结果均为自编模拟数据，所有场景明确标记 `network_request_sent: false`。

边界说明：三类“正确选择”来自固定模拟模型响应，只验证响应解析、注册表和执行链路，不代表真实 DeepSeek 在 `tool_choice="auto"` 下的选择准确率。当前只提取第一个 Tool Call；多调用、结果回传和循环属于第 3 周。

最终提炼评审：

| 产物 | 结论 | 原因 |
| --- | --- | --- |
| 三工具参数模型、strict Schema、请求与响应合同 | 迁入主项目 | 可复用、无真实数据、已有测试 |
| 白名单注册表、稳定错误和执行超时 | 迁入主项目 | 属于通用安全执行边界，已有测试 |
| 三个模拟 handler | 保留为学习样例 | 返回自编数据，不是正式公开资料客户端 |
| 六场景 CLI 与固定模拟模型响应 | 保留为学习样例 | 用于离线验收，不应混入业务包 |
| 动态执行、真实患者输入、任意 URL 工具 | 废弃/禁止 | 违反白名单或数据安全边界 |

## 真实单轮 Tool Call 验收（2026-07-23）

真实链路发送三个 strict 工具到 DeepSeek Beta 接口，解析第一个真实 `tool_calls`，再交给本地注册表执行模拟 handler。工具结果不回传模型。

兼容性问题与修正：

1. DeepSeek 当前默认 thinking mode；指定函数 `tool_choice` 返回 HTTP 400，说明 thinking mode 不支持该选择方式。本阶段显式设置 `thinking={"type":"disabled"}`。
2. 真实 `tool_calls[0]` 比文档示例多出 `index: 0`；本地 `ToolCall` 模型增加非负可选 `index`，同时继续禁止其他未知字段。
3. 受控环境的代理变量包含非法端口；真实验收仅在该进程中清除代理变量，不修改系统配置。

正式 CLI 验收结果：

| `tool_choice` | 模型返回 | 本地执行 | Latency | Total Tokens |
| --- | --- | --- | ---: | ---: |
| 指定 `search_pubmed` | `search_pubmed` | 模拟 PubMed handler 成功 | 1031 ms | 446 |
| `auto` | `search_pubmed` | 模拟 PubMed handler 成功 | 1290 ms | 706 |

两次成功共 1152 Token，均记录 request ID、模型、延迟、usage 和工具名；账本不包含 Tool arguments、完整 Prompt、API Key 或模拟结果正文。

真实单轮验收边界：

- [x] 实际发送三个工具定义，指定函数和 `auto` 均收到真实 Tool Call。
- [x] 真实 Tool Call 通过 Pydantic 响应模型和对应参数模型校验。
- [x] 本地白名单注册表执行模型选择的模拟 handler。
- [x] 真实调用复用每日 Token 预算和安全账本。
- [x] 工具结果明确标记 `tool_result_returned_to_model: false`。
- [ ] `role=tool` 回传、第二次模型请求和最多 3 步循环留到第 3 周。

补充风险：HTTP 200 但本地响应解析失败的调用同样可能消耗 Token，而当前预算账本只累计成功记录中的 usage；正式系统需要在错误响应可得 usage 时也计入预算。

## 关键结论

- Tool Calls 是受控动作协议：模型建议，应用校验并执行。
- 第一个实验应强制一个工具，隔离 `auto` 路由的不确定性。
- strict mode 是 Beta 的格式保障，不是权限、安全或业务正确性保障。
- 服务端 strict Schema 和本地 Pydantic 业务模型应分层；现有 Pydantic Schema 不能直接复用。
- 本周仍停留在单轮请求结构与校验，不提前实现多轮 Tool Calls、思考内容回传或 Agent Loop。
