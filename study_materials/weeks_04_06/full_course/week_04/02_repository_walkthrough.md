# 第 4 周代码导读：当前仓库怎样测试

本章不重新实现代码，而是带着问题阅读现有文件。所有路径都相对仓库根目录。

## 阅读路线

```text
src/med_evidence_agent/api.py
  -> tests/test_api.py
  -> labs/sprint_02/agent_loop.py
  -> tests/test_agent_loop.py
  -> tests/test_agent_loop_errors.py
  -> labs/sprint_02/stream_reader.py
  -> tests/test_stream_reader.py
```

## 第一站：API 的真实边界

打开 `src/med_evidence_agent/api.py`，先找三件事：

1. `AnalyzeRequest` 在哪里拒绝非法或私密输入；
2. `get_analyzer()` 为什么不能在测试中真实运行；
3. 三类异常怎样映射为 HTTP 429、504、502。

### 输入校验发生在依赖调用前

FastAPI 先解析 `AnalyzeRequest`，成功后才调用 endpoint 依赖。这意味着输入拒绝测试还应证明 analyzer 没被调用。
只断言 422 没有证明这一点。

可设计一个会立即失败的依赖：

```python
class FailIfCalledAnalyzer:
    def analyze(self, topic: str):
        raise AssertionError("invalid input must not reach analyzer")
```

把它作为 override，然后发送非法输入。如果测试仍得到 422，说明输入在 analyzer 前被拦截。

### 安全错误字段

`_safe_error_detail()` 使用允许字段集合。阅读时问：

- 上游 `message` 是否进入响应？
- request ID 是否保留？
- timeout 秒数是否保留？
- token budget 是否保留？

建议新增表驱动测试，遍历错误记录中的危险字段，确认不出现在 JSON 响应中。

## 第二站：`tests/test_api.py` 的重复结构

当前多个测试重复：

```python
app.dependency_overrides[get_analyzer] = lambda: StubAnalyzer()
try:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(...) as client:
        response = await client.post(...)
finally:
    app.dependency_overrides.clear()
```

第 4 周适合提炼 fixture，但不要现在提前改。先写出目标：

```python
@pytest.fixture
def override_analyzer():
    def apply(analyzer):
        app.dependency_overrides[get_analyzer] = lambda: analyzer

    yield apply
    app.dependency_overrides.clear()
```

然后测试可以先应用不同 analyzer，再通过独立 client fixture 发请求。

为什么不把所有逻辑塞进一个全局 client？

- 每个测试需要不同 analyzer；
- 全局 app 有可变 override；
- 并发或失败清理时容易互相污染；
- function scope 更符合隔离需求。

## 第三站：成功 Loop 的消息顺序

打开 `tests/test_agent_loop.py` 的成功测试。它同时验证了五层合同：

1. 终态是 answer；
2. 两次模型决策；
3. 工具只执行一次；
4. 来源 ID 存在；
5. 消息角色顺序正确。

逐行解释下面的序列：

```text
user
assistant(tool_calls)
tool(tool_call_id, result)
assistant(answer)
```

如果少了 `assistant(tool_calls)` 就直接写 tool message，消息协议会断裂；如果 tool call ID 不一致，模型不能知道
observation 属于哪个调用。

## 第四站：重复调用指纹

成功测试之外，阅读：

```python
'{"query": "diabetes exercise", "limit": 1}'
'{"limit": 1, "query": "diabetes exercise"}'
```

两段 JSON 字符串不同，但语义相同。重复检测不能直接 hash 原始字符串，而应：

```text
parse JSON
  -> Pydantic validation
  -> normalized model dump
  -> stable key order
  -> tool name + normalized arguments
  -> fingerprint
```

应继续补的测试思路：

- 空格不同；
- JSON 字段顺序不同；
- Pydantic 默认值显式与隐式；
- 工具名不同但参数相同；
- 大小写是否应该等价由业务合同决定，不能擅自转换。

## 第五站：最大步数

现有测试用三次模型决策，只有前两次工具被执行：

```python
assert result.steps_used == 3
assert result.tool_execution_count == 2
assert len(calls) == 2
```

这里同时保护“模型可以被问第三次”和“第三次工具不能执行”。如果只断言最终
`MAX_STEPS_EXCEEDED`，实现可能已经错误执行第三次工具后才停止。

## 第六站：错误 observation

打开 `tests/test_agent_loop_errors.py`。对三类失败逐项比较：

| 失败 | handler 是否开始 | 执行计数 | observation |
| --- | --- | --- | --- |
| 非法参数 | 否 | 0 | error count + tool name |
| 未知工具 | 否 | 0 | stable error type + tool name |
| timeout | 是 | 1 | timeout seconds + tool name |

然后看安全日志断言：

```python
assert "diabetes exercise" not in safe_logs
assert "limit" not in safe_logs
assert "records" not in safe_logs
```

这类负断言很重要，但最好再加结构断言：允许字段集合必须精确匹配。单纯搜索几个字符串可能漏掉新的敏感字段。

## 第七站：流式协议

`stream_reader.py` 是独立实验。阅读时区分：

- SSE transport 行；
- JSON chunk；
- `delta.reasoning_content`；
- `delta.content`；
- `finish_reason`；
- usage；
- `[DONE]`。

测试必须覆盖：

- keep-alive 和空行被忽略；
- 多个 content delta 按顺序连接；
- reasoning 与 content 分开；
- 损坏 JSON；
- 非法 delta 类型；
- 没有 `[DONE]`。

为什么流式解析不应直接混入首个 Agent Loop？

它们是两个独立复杂度：一个处理状态决策，一个处理传输协议。先分别证明正确，再做集成，失败时才知道是哪层出错。

## 第八站：现有测试的改进清单

第 4 周正式开始时可评审：

- API client 与 dependency override fixture；
- analyzer 未调用断言；
- 429/504/502 的参数化错误映射；
- 安全响应字段的精确集合；
- `tmp_path` 隔离运行账本；
- `caplog` 检查日志元数据与脱敏；
- 固定 JSON trace 的离线回放；
- 15 条端到端场景矩阵；
- 测试命名统一为“条件 + 行为 + 结果”。

这不是现在就必须全部修改的任务列表。第 3 周提炼后，正式主项目模块边界可能改变，届时再根据真实结构落地。

## 阅读检查

不看代码，尝试画出：

```text
POST /analyze
  -> request validation
  -> dependency override
  -> stub/fake analyzer
  -> HTTP response
```

以及：

```text
Fake Model
  -> tool call
  -> registry validation
  -> handler
  -> safe observation
  -> terminal decision
```

能画对角色和失败边界，才进入实验章。

