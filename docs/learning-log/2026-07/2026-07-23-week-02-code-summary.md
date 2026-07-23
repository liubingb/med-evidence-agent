> 返回 [2026 年 7 月学习记录索引](README.md)。

# 2026-07-23｜第二周代码总结与调用链路

状态：第 2 周离线 Demo、真实单轮 Tool Call、主项目提炼评审和自动测试均已完成。

## 这份文档解决什么问题

这是一份代码阅读导航。目标不是重复 Tool Calls 理论，而是回答：

- 应该从哪个文件开始看？
- 每个文件在调用链中负责什么？
- 给模型的工具说明和本地 Python 注册有什么区别？
- 模型返回 Tool Call 后，Python 怎样找到、校验并执行 handler？
- 当前链路在哪里结束，哪些能力留到第 3 周？

第二周最终实现的是“真实单轮 Tool Call”：

```text
公开医学问题
→ DeepSeek 返回真实 Tool Call
→ Python 执行一个本地模拟工具
→ CLI 输出工具结果
→ 停止
```

当前不会把工具结果作为 `role=tool` 回传模型，也不会进行第二次模型请求。

## 最推荐的代码阅读顺序

不要先读所有测试和错误分支。先顺着成功链路阅读：

1. [`real_single_tool_call.py`](../../../labs/sprint_01/real_single_tool_call.py)：真实单轮 CLI 入口。
2. [`analyzer.py`](../../../src/med_evidence_agent/analyzer.py)：预算检查和安全记录编排。
3. [`deepseek_client.py`](../../../src/med_evidence_agent/deepseek_client.py)：HTTPX 请求和真实 Tool Call 响应解析。
4. [`tool_calling.py`](../../../src/med_evidence_agent/tool_calling.py)：三个工具合同、请求 payload 和 `ToolCall` 数据模型。
5. [`mock_tool_handlers.py`](../../../labs/sprint_01/mock_tool_handlers.py)：Python handler 实体和本地注册过程。
6. [`tool_registry.py`](../../../src/med_evidence_agent/tool_registry.py)：按名称查找、参数校验、超时和执行。
7. [`run_log.py`](../../../src/med_evidence_agent/run_log.py)：安全调用账本。
8. 最后再看测试和错误模型。

## 文件职责总表

| 文件 | 主要职责 | 先看哪些符号 |
| --- | --- | --- |
| [`labs/sprint_01/real_single_tool_call.py`](../../../labs/sprint_01/real_single_tool_call.py) | 组装配置、预算、Client 和注册表；串起真实单轮成功链路 | `main()` |
| [`src/med_evidence_agent/analyzer.py`](../../../src/med_evidence_agent/analyzer.py) | 请求前检查每日 Token 预算，请求后写安全日志 | `DailyTokenBudget`、`ToolCallSelector` |
| [`src/med_evidence_agent/deepseek_client.py`](../../../src/med_evidence_agent/deepseek_client.py) | 使用 HTTPX 请求 DeepSeek Beta，解析真实响应 | `select_tool()`、`_send_tool_call()` |
| [`src/med_evidence_agent/tool_calling.py`](../../../src/med_evidence_agent/tool_calling.py) | Pydantic 参数模型、strict Schema、工具说明、请求与响应合同 | `all_tool_definitions()`、`build_tool_selection_payload()`、`extract_first_tool_call()` |
| [`labs/sprint_01/mock_tool_handlers.py`](../../../labs/sprint_01/mock_tool_handlers.py) | 提供三个模拟 Python handler，并把它们注册进本地白名单 | `mock_search_pubmed()`、`build_demo_tool_registry()` |
| [`src/med_evidence_agent/tool_registry.py`](../../../src/med_evidence_agent/tool_registry.py) | 保存本地工具定义，校验模型 arguments，限时执行 handler | `ToolDefinition`、`register()`、`execute()` |
| [`src/med_evidence_agent/tool_errors.py`](../../../src/med_evidence_agent/tool_errors.py) | 稳定表示无效响应、未知工具、非法参数和超时 | 四个 Tool 错误类型 |
| [`src/med_evidence_agent/run_log.py`](../../../src/med_evidence_agent/run_log.py) | 记录 request ID、延迟、usage 和工具名；不记录 arguments | `record_tool_call_success()` |
| [`src/med_evidence_agent/settings.py`](../../../src/med_evidence_agent/settings.py) | 从环境变量读取普通 API 地址、Beta Tool 地址、模型、超时和预算 | `Settings` |
| [`labs/sprint_01/tool_registry_demo.py`](../../../labs/sprint_01/tool_registry_demo.py) | 不联网地演示成功、非法、未知和超时场景 | `main()`、`_simulated_response()` |
| [`tests/test_deepseek_client.py`](../../../tests/test_deepseek_client.py) | 用 MockTransport 验证真实请求形状和响应解析 | 名称含 `tool_call` 的测试 |
| [`tests/test_tool_registry.py`](../../../tests/test_tool_registry.py) | 验证注册、分发、非法参数、未知工具和超时 | 全文件 |

## 完整真实单轮调用链

### 线性成功链路速查

```text
[labs/sprint_01/real_single_tool_call.py :: build_parser()]
读取 --topic 和 --tool-choice
    ↓
[labs/sprint_01/real_single_tool_call.py :: main()]
创建 Settings、RunRecorder、DailyTokenBudget、DeepSeekClient、ToolCallSelector
    ↓
[src/med_evidence_agent/analyzer.py :: ToolCallSelector.select_tool()]
编排“预算检查 → 真实模型请求 → 安全日志”
    ↓
[src/med_evidence_agent/analyzer.py :: DailyTokenBudget.ensure_available()]
读取 UTC 当日成功 Token；预算耗尽时在 HTTP 请求前停止
    ↓
[src/med_evidence_agent/deepseek_client.py :: DeepSeekClient.select_tool()]
选择注入的 Mock Client 或创建真实 HTTPX Client
    ↓
[src/med_evidence_agent/deepseek_client.py :: DeepSeekClient._send_tool_call()]
开始真实单轮 Tool Call 请求
    ↓
[src/med_evidence_agent/tool_calling.py :: build_tool_selection_payload()]
构造 messages、三个 tools、tool_choice、thinking 和 max_tokens
    ↓
[src/med_evidence_agent/tool_calling.py :: all_tool_definitions()]
汇总 search_pubmed、search_trials、get_source_metadata 三个工具说明
    ↓
[src/med_evidence_agent/deepseek_client.py :: DeepSeekClient._send_tool_call()]
HTTPX POST DeepSeek Beta /chat/completions
    ↓
[外部 DeepSeek API]
返回真实 tool_calls：index、call id、function.name、function.arguments
    ↓
[src/med_evidence_agent/tool_calling.py :: extract_first_tool_call()]
提取 tool_calls[0] 并调用 ToolCall.model_validate() 校验响应合同
    ↓
[src/med_evidence_agent/deepseek_client.py :: DeepSeekClient._send_tool_call()]
组装 ToolCallResult：ToolCall、request ID、model、latency、usage
    ↓
[src/med_evidence_agent/analyzer.py :: ToolCallSelector.select_tool()]
把 ToolCallResult 交给安全账本
    ↓
[src/med_evidence_agent/run_log.py :: RunRecorder.record_tool_call_success()]
只记录 request ID、latency、usage、tool name，不记录 arguments
    ↓
[labs/sprint_01/real_single_tool_call.py :: main()]
调用 build_demo_tool_registry() 创建本地工具注册表
    ↓
[labs/sprint_01/mock_tool_handlers.py :: build_demo_tool_registry()]
创建 ToolRegistry，并为三个 Python handler 构造 ToolDefinition
    ↓
[src/med_evidence_agent/tool_registry.py :: ToolRegistry.register()]
注册名称、Pydantic 参数模型、handler 实体和 timeout_seconds
    ├── search_pubmed → SearchPubMedArgs → mock_search_pubmed()
    ├── search_trials → SearchTrialsArgs → mock_search_trials()
    └── get_source_metadata → GetSourceMetadataArgs → mock_get_source_metadata()
    ↓
[labs/sprint_01/real_single_tool_call.py :: main()]
把模型返回的 function.name 和 function.arguments 交给 registry.execute()
    ↓
[src/med_evidence_agent/tool_registry.py :: ToolRegistry.execute()]
调用 get() 按精确名称查找白名单 ToolDefinition
    ↓
[src/med_evidence_agent/tool_registry.py :: ToolRegistry.get()]
找到 search_pubmed；未找到时抛出 UnknownToolError
    ↓
[src/med_evidence_agent/tool_registry.py :: ToolRegistry.execute()]
调用 definition.arguments_model.model_validate_json(arguments)
    ↓
[src/med_evidence_agent/tool_calling.py :: SearchPubMedArgs]
校验 query、limit、类型、长度、范围和额外字段
    ↓
[src/med_evidence_agent/tool_registry.py :: ToolRegistry.execute()]
使用 asyncio.wait_for() 按 timeout_seconds 限时执行 handler
    ↓
[labs/sprint_01/mock_tool_handlers.py :: mock_search_pubmed()]
执行 Python 函数实体并返回自行编写的模拟 PubMed 记录
    ↓
[labs/sprint_01/real_single_tool_call.py :: main()]
打印 ToolCall 元数据和模拟工具结果
    ↓
[labs/sprint_01/real_single_tool_call.py :: main()]
单轮结束：tool_result_returned_to_model=false，不发起第二次模型请求
```

上面是只保留成功路径的速查版；下面的时序图展示同一链路中各对象之间的调用关系。

```mermaid
sequenceDiagram
    autonumber

    actor User as 用户
    participant CLI as real_single_tool_call.py
    participant Selector as ToolCallSelector
    participant Budget as DailyTokenBudget
    participant Client as DeepSeekClient
    participant Contract as tool_calling.py
    participant DeepSeek as DeepSeek API
    participant Recorder as RunRecorder
    participant Factory as build_demo_tool_registry
    participant Registry as ToolRegistry
    participant Args as Pydantic 参数模型
    participant Handler as Python mock handler

    User->>CLI: 输入公开医学问题
    CLI->>Selector: select_tool(topic, tool_name)
    Selector->>Budget: ensure_available()
    Budget-->>Selector: Token 预算可用

    Selector->>Client: select_tool(topic)
    Client->>Contract: build_tool_selection_payload()
    Contract-->>Client: messages + 3 tools + tool_choice
    Client->>DeepSeek: HTTPX POST /beta/chat/completions
    DeepSeek-->>Client: 真实 tool_calls + usage
    Client->>Contract: extract_first_tool_call(response)
    Contract-->>Client: ToolCallResult
    Client-->>Selector: ToolCallResult
    Selector->>Recorder: 记录 request ID、latency、usage、tool name
    Selector-->>CLI: 返回模型选择结果

    CLI->>Factory: build_demo_tool_registry()
    Factory->>Registry: register(search_pubmed)
    Factory->>Registry: register(search_trials)
    Factory->>Registry: register(get_source_metadata)
    Factory-->>CLI: ToolRegistry

    CLI->>Registry: execute(name, arguments)
    Registry->>Registry: get(name) 白名单查找
    Registry->>Args: model_validate_json(arguments)
    Args-->>Registry: 已校验参数对象
    Registry->>Handler: asyncio.wait_for(handler(args))
    Handler-->>Registry: 模拟工具结果
    Registry-->>CLI: result
    CLI-->>User: 输出 JSON 后停止

    Note over CLI,DeepSeek: 当前不发送 role=tool，也不进行第二次模型请求
```

## 两种“工具注册”必须分清

### 1. 给模型声明工具

位置：`tool_calling.py`。

```python
def all_tool_definitions():
    return [
        search_pubmed_tool_definition(),
        search_trials_tool_definition(),
        get_source_metadata_tool_definition(),
    ]
```

它生成 JSON 工具说明：

```json
{
  "name": "search_pubmed",
  "description": "...",
  "strict": true,
  "parameters": {}
}
```

模型只能看到工具名称、描述和参数 Schema，看不到 Python 函数实体。

### 2. 在 Python 本地注册函数实体

位置：`mock_tool_handlers.py`。

```python
registry.register(
    ToolDefinition(
        name="search_pubmed",
        arguments_model=SearchPubMedArgs,
        handler=mock_search_pubmed,
        timeout_seconds=1.0,
    )
)
```

它建立本地映射：

```text
search_pubmed
→ SearchPubMedArgs
→ mock_search_pubmed
→ 1 秒超时
```

两边通过完全相同的 `name` 连接：

```text
模型工具说明 name
        ↓
模型返回 function.name
        ↓
本地 ToolDefinition.name
        ↓
Python handler
```

## 成功链路逐步对应到代码

### 第 1 步：CLI 组装依赖

`real_single_tool_call.py` 的 `main()` 创建：

```text
Settings
RunRecorder
DailyTokenBudget
DeepSeekClient
ToolCallSelector
```

然后调用：

```python
selection = selector.select_tool(topic, tool_name=forced_tool_name)
```

### 第 2 步：预算检查

`ToolCallSelector.select_tool()` 先执行：

```python
self.budget.ensure_available()
```

预算耗尽时，不创建外部请求。

### 第 3 步：构造真实请求

`DeepSeekClient._send_tool_call()` 调用：

```python
build_tool_selection_payload(...)
```

请求包含：

```text
公开医学问题
三个 strict 工具
tool_choice=auto 或指定函数
thinking.type=disabled
max_tokens
```

本阶段关闭 thinking，是因为真实验收确认 thinking mode 不支持指定函数 `tool_choice`。

### 第 4 步：HTTPX 调用 DeepSeek

```python
response = client.post(
    ".../beta/chat/completions",
    json=payload,
)
```

DeepSeek 返回的核心数据：

```json
{
  "id": "call_...",
  "index": 0,
  "type": "function",
  "function": {
    "name": "search_pubmed",
    "arguments": "{\"query\":\"...\",\"limit\":10}"
  }
}
```

### 第 5 步：响应合同校验

`extract_first_tool_call()` 从响应中取第一个调用，再通过 `ToolCall` Pydantic 模型校验：

```text
index
id
type=function
function.name
function.arguments
```

### 第 6 步：本地注册三个 handler

CLI 调用：

```python
registry = build_demo_tool_registry()
```

这一步只在当前 Python 进程内创建白名单，不会注册到 DeepSeek 平台。

### 第 7 步：按模型返回名称执行

```python
result = await registry.execute(
    selection.tool_call.function.name,
    selection.tool_call.function.arguments,
)
```

`ToolRegistry.execute()` 的固定顺序：

```text
查白名单名称
→ 找到该工具的 Pydantic 参数模型
→ 校验 JSON arguments
→ 使用 asyncio.wait_for 限时执行 handler
→ 返回结果
```

## 错误分支

| 失败位置 | 错误 | 是否执行 handler |
| --- | --- | --- |
| DeepSeek 响应缺少合法 `tool_calls` | `InvalidToolCallError` / `DeepSeekResponseError` | 否 |
| 模型返回未注册名称 | `UnknownToolError` | 否 |
| arguments 不是合法 JSON 或字段不合法 | `InvalidToolArgumentsError` | 否 |
| handler 超过配置时间 | `ToolTimeoutError` | 已启动但会被取消 |
| HTTP 401/400/429/500 | `DeepSeekHTTPError` | 否 |
| 网络或读取超时 | `DeepSeekNetworkError` / `DeepSeekTimeoutError` | 否 |

禁止使用：

```python
eval(tool_name)(arguments)
```

模型输出是不可信输入，只能执行提前放入本地注册表的白名单函数。

## 如何运行和观察

### 先运行离线链路

```bash
uv run python labs/sprint_01/tool_registry_demo.py --scenario paper
uv run python labs/sprint_01/tool_registry_demo.py --scenario invalid
uv run python labs/sprint_01/tool_registry_demo.py --scenario unknown
uv run python labs/sprint_01/tool_registry_demo.py --scenario timeout
```

离线 Demo 不调用 DeepSeek、不消耗 Token。

### 再运行真实单轮链路

```bash
# 强制 search_pubmed，验证协议
uv run python labs/sprint_01/real_single_tool_call.py --tool-choice search_pubmed

# 让 DeepSeek 在三个工具中自动选择
uv run python labs/sprint_01/real_single_tool_call.py --tool-choice auto
```

真实命令会消耗 Token，并写入被 Git 忽略的 `runs.jsonl`。账本只保存 request ID、延迟、usage 和工具名，不保存 Prompt、arguments、密钥或工具结果正文。

## 测试阅读导航

```bash
# DeepSeek 请求、真实响应形状和 tool_choice
uv run pytest tests/test_deepseek_client.py -k tool_call -vv

# 本地注册、参数校验、未知工具和超时
uv run pytest tests/test_tool_registry.py -vv

# 离线 CLI 场景
uv run pytest tests/test_tool_registry_demo.py -vv

# 全量回归
uv run pytest
```

当前全量结果：`69 passed`。

## 当前明确没有实现什么

- 没有真实 PubMed 或 ClinicalTrials API handler。
- 没有把工具结果作为 `role=tool` 回传 DeepSeek。
- 没有第二次模型请求。
- 没有多 Tool Call 并行执行。
- 没有最多 3 步 Agent Loop。
- 没有流式输出。

这些是第 3 周及后续任务，不应混入第二周单轮调用代码。

## 一句话记忆

```text
tools 告诉模型“可以请求什么”；
ToolRegistry 告诉 Python“名称对应哪个函数”；
模型返回的 function.name 把两边连接起来；
真正执行函数的是 Python，不是模型。
```
