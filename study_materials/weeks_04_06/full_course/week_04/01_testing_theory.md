# 第 4 周原理课：怎样测试 Agent 系统

## 1. 为什么普通 API 测试不够

传统 CRUD 接口通常接近：

```text
request -> validate -> database -> response
```

Agent Loop 多了模型决策、工具执行、循环控制和消息历史：

```text
request
  -> input validation
  -> model decision
  -> tool argument validation
  -> tool execution
  -> observation
  -> next model decision
  -> terminal answer / clarify / refuse
```

一次请求可能正确返回 HTTP 200，却在内部犯了严重错误：

- 相同工具执行了两次；
- timeout 后后台任务仍继续；
- 第三次工具调用突破最大步数；
- 模型请求了白名单外工具；
- 错误日志记录了工具参数正文；
- answer 没有任何来源；
- tool message 使用了错误的 `tool_call_id`。

所以 Agent 测试不能只看最终文本，还要验证过程不变量。

## 2. 先定义“不变量”

不变量是任何场景下都不能破坏的规则。本项目最重要的不变量：

### 执行不变量

- 未知工具执行次数必须是 0；
- 参数校验失败时 handler 执行次数必须是 0；
- 相同工具与规范化参数最多执行一次；
- 超过最大模型轮次的工具调用不得执行；
- timeout 后协程被取消，不能留下后台副作用。

### 消息不变量

- 每个 `role=tool` 消息使用原始 `tool_call_id`；
- 工具执行前有对应 assistant tool call；
- 工具 observation 后才允许下一次模型决策；
- 终态 answer 的来源 ID 非空；
- error observation 只含稳定、安全字段。

### 数据安全不变量

- 不记录 API Key；
- 不记录完整 Prompt；
- 不记录 Tool arguments；
- 不记录工具结果正文；
- 不记录真实患者资料或公司内部信息。

测试用例的价值，来自它保护了哪条不变量，而不是来自数量。

## 3. 测试替身的四种角色

### Stub：固定返回

Stub 只提供预设结果，不关心如何被调用。

```python
class StubAnalyzer:
    def analyze(self, topic: str) -> EvidenceQueryResult:
        return fixed_result(topic)
```

适合 API 层：我们只想验证 HTTP 合同，不想调用真实模型。

### Fake：有简化但可工作的实现

`ScriptedModel` 是 Fake。它按脚本依次返回决策，同时保存调用次数和收到的消息。它不是模型服务，但能参与完整 Loop。

```python
model = ScriptedModel(
    [
        tool_call_decision,
        answer_decision,
    ]
)
```

适合验证状态迁移和消息历史。

### Mock：验证交互

Mock 关心“是否调用、调用几次、传了什么”。标准库 `AsyncMock` 可以验证 async 边界：

```python
from unittest.mock import AsyncMock

handler = AsyncMock(return_value={"records": []})
await handler(valid_args)
handler.assert_awaited_once_with(valid_args)
```

适合证明非法参数没有调用 handler，或者成功路径只调用一次。

### Spy：保留真实行为并记录调用

Spy 包装真实函数，在不替换核心行为的前提下记录交互。只有确实需要真实行为时再用，避免让单元测试变重。

## 4. fixture 的依赖图

pytest fixture 本质上是按参数名解析的依赖图：

```python
@pytest.fixture
def stub_analyzer() -> StubAnalyzer:
    return StubAnalyzer()


@pytest.fixture
async def api_client(stub_analyzer: StubAnalyzer):
    ...
```

`api_client` 声明需要 `stub_analyzer`，pytest 会先创建 analyzer，再创建 client，最后按相反顺序清理。

### yield fixture

```python
@pytest.fixture
async def api_client():
    app.dependency_overrides[get_analyzer] = lambda: StubAnalyzer()
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
```

这里 `finally` 是关键。即使测试断言失败，override 也会清理，否则下一个测试可能继承错误依赖，形成顺序相关测试。

### fixture scope

| scope | 生命周期 | 适合 |
| --- | --- | --- |
| function | 每个测试一次 | 默认选择，状态隔离最好 |
| class | 每个测试类一次 | 少量只读昂贵对象 |
| module | 每个文件一次 | 明确不会被测试修改的资源 |
| session | 整次 pytest 一次 | 极昂贵且严格只读的资源 |

Agent 测试有调用次数、消息历史和注册表状态，优先 function scope。

## 5. Arrange / Act / Assert

清晰测试通常有三个阶段：

```python
async def test_unknown_tool_is_not_executed() -> None:
    # Arrange：准备输入、Fake Model 和带计数的 registry
    calls = []
    model = ScriptedModel([unknown_tool_call, refuse_decision])
    registry = make_registry(calls)

    # Act：只执行一个核心行为
    result = await AgentLoop(model=model, registry=registry).run("公开医学主题")

    # Assert：终态 + 过程不变量
    assert result.status is AgentRunStatus.REFUSE
    assert calls == []
    assert result.tool_execution_count == 0
```

常见坏味道：

- 一个测试执行三个不同业务操作；
- Arrange 比被测代码复杂；
- 只断言输出中“包含某段自然语言”；
- 多个测试依赖前一个测试留下的文件；
- 测试名不能表达行为和预期。

## 6. 状态测试优先于文本测试

模型生成文本会变，但协议状态应该稳定。优先断言：

```python
assert result.status is AgentRunStatus.REFUSE
assert result.steps_used == 2
assert result.tool_execution_count == 0
assert result.messages[2]["tool_call_id"] == "call-unknown-001"
```

自然语言只检查最小合同，例如非空、存在来源 ID 或使用固定 Fake 输出。不要对真实模型文本做整段快照。

## 7. 测试 timeout 的正确方式

只断言 `ToolTimeoutError` 不够。真正的风险是被超时的 handler 仍然运行。

```python
cancelled: list[bool] = []


async def slow_handler(arguments):
    try:
        await asyncio.sleep(10)
    except asyncio.CancelledError:
        cancelled.append(True)
        raise
```

断言应该包含：

```python
assert result.status is AgentRunStatus.REFUSE
assert cancelled == [True]
assert result.tool_execution_count == 1
```

“开始执行过一次”和“完成了副作用”不是一回事。正式有副作用工具还需要幂等键或补偿机制，第 13 周再深入。

## 8. 错误注入

要验证错误处理，必须可控地制造失败：

| 失败 | 注入位置 | 稳定预期 |
| --- | --- | --- |
| 非法 JSON arguments | Fake Model 决策 | invalid arguments |
| 未知工具 | Fake Model 工具名 | unknown tool |
| timeout | 慢 handler + 极短 timeout | task cancelled |
| 上游 429 | HTTP mock response | provider error mapping |
| 损坏 SSE | 固定 SSE 行 | stream error |
| 预算耗尽 | Stub budget/recorder | HTTP 429 |

不要通过真的断网、等几十秒或消耗真实额度来测试这些路径。

## 9. 参数化的判断标准

适合参数化：

```python
@pytest.mark.parametrize(
    ("topic", "expected_status"),
    [
        ("", 422),
        ("  ", 422),
        ("真实病历", 422),
    ],
)
async def test_rejected_topics(topic: str, expected_status: int, api_client) -> None:
    response = await api_client.post("/analyze", json={"topic": topic})
    assert response.status_code == expected_status
```

不适合参数化：每个场景需要完全不同的 Fake、断言和消息历史。过度参数化会把业务含义藏在 tuple 索引里。

## 10. 停下来想一想

先不看后续答案，写下你的回答：

1. 一个请求最终 refuse，为什么仍可能是一个失败的测试结果？
2. `tool_execution_count == 0` 与 `calls == []` 为什么有时都要断言？
3. fixture 使用 session scope 复用 `ScriptedModel` 会有什么风险？
4. 为什么错误 observation 不应该保存模型传来的原始 arguments？
5. 测试真实模型输出时，哪些部分可以稳定断言，哪些不可以？

## 本课掌握标准

你能拿一个新场景，先写出要保护的不变量，再选择 Stub、Fake 或 Mock，并设计终态、调用次数、消息顺序和
安全字段断言。做到这一点，才算真正理解 Agent 测试。

