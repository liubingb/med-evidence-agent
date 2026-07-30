# 第 4 周动手实验

这些实验现在可以先在纸上或临时分支练习；正式代码修改应等第 3 周提炼完成后进行。

## Lab 1：设计安全的 API client fixture

### 目标

消除 `tests/test_api.py` 重复 setup/teardown，并保证测试失败时 override 也会清理。

### 要求

- client 使用 `httpx.ASGITransport`；
- analyzer 可以由每个测试传入；
- fixture 为 function scope；
- teardown 后 `app.dependency_overrides == {}`；
- 不访问网络。

### 验收

写两个测试：

1. 第一个使用成功 analyzer；
2. 第二个不设置 override，证明没有继承第一个测试的 analyzer。

### 思考

如果第二个测试真的调用 `get_analyzer()`，可能读取环境和发起外部请求。怎样既证明清理成功，又不让它越过安全边界？

提示：测试 teardown 后的字典状态，或覆盖 `get_analyzer` 本身为“被调用即失败”的安全替身。

## Lab 2：证明非法输入不会调用 analyzer

### 目标

对空主题、真实病历标记和额外字段分别测试。

### 替身

```python
class CountingAnalyzer:
    def __init__(self) -> None:
        self.call_count = 0

    def analyze(self, topic: str):
        self.call_count += 1
        raise AssertionError("must not be called")
```

### 验收

- HTTP 422；
- `call_count == 0`；
- response 不回显敏感输入；
- 没有网络调用。

## Lab 3：错误映射表

### 目标

用参数化覆盖：

| analyzer 抛出 | HTTP 状态 |
| --- | --- |
| `DailyTokenBudgetExceeded` | 429 |
| `DeepSeekTimeoutError` | 504 |
| 其他 `DeepSeekClientError` | 502 |

### 额外断言

- 响应只包含白名单字段；
- 构造的上游秘密消息不出现在序列化响应；
- `request_id` 如果存在应保留。

## Lab 4：重复调用等价类

### 目标

设计至少五组 arguments：

1. JSON 字段顺序不同；
2. 空格不同；
3. 默认值显式与隐式；
4. query 内容不同；
5. 工具名不同。

### 任务

先写表：

| A | B | 应视为重复？ | 理由 |
| --- | --- | --- | --- |

然后再写测试。不要让实现反过来决定业务语义。

## Lab 5：timeout 取消

### 目标

证明 handler：

- 已开始；
- 收到 `CancelledError`；
- 没有完成“副作用”；
- observation 不含 arguments。

### 模拟状态

```python
events: list[str] = []


async def slow_handler(arguments):
    events.append("started")
    try:
        await asyncio.sleep(1)
        events.append("side_effect_completed")
    except asyncio.CancelledError:
        events.append("cancelled")
        raise
```

期望：

```python
assert events == ["started", "cancelled"]
```

## Lab 6：最大步数的边界值

### 目标

分别测试：

- `max_model_turns=1`；
- 恰好在最后一轮 answer；
- 最后一轮仍 tool call；
- 配置为 0 或负数时构造器如何处理。

### 重点

不要只测默认值 3。边界值最容易暴露 off-by-one。

## Lab 7：安全 step log

### 目标

定义 step log 的允许字段：

```text
model_turn
decision_type
status
tool_name
tool_call_id
```

构造包含明显哨兵值的输入：

```text
PROMPT_SECRET_SENTINEL
ARGUMENT_SECRET_SENTINEL
TOOL_RESULT_SECRET_SENTINEL
```

序列化全部 step log 后，断言三个哨兵值均不存在，并断言每条记录的 key 集合不超过允许字段。

## Lab 8：异常 trace 回放

### case 文件

```json
{
  "case_id": "unknown-tool-001",
  "topic_fixture": "public_topic",
  "model_decisions": [
    {
      "type": "tool_call",
      "id": "call-001",
      "name": "delete_database",
      "arguments_fixture": "empty_object"
    },
    {
      "type": "terminal",
      "status": "refuse"
    }
  ],
  "expected": {
    "status": "refuse",
    "steps": 2,
    "tool_executions": 0
  }
}
```

### 要求

- fixture 名称映射到自行编写的安全内容；
- trace 不保存原始敏感正文；
- 回放不访问网络；
- 失败信息指出 case ID 和不一致字段；
- 至少回放 unknown tool、timeout、repeat 三种 case。

## Lab 9：15 条集成矩阵

不要直接写代码，先填写：

| ID | 输入类型 | 模型脚本 | 工具结果 | 终态 | 执行次数 | 安全断言 |
| --- | --- | --- | --- | --- | --- | --- |

要求：

- 8 条正常；
- 7 条异常/安全；
- 每条都写出它保护的不变量；
- 不能只靠不同 topic 凑数量。

## Lab 10：测试可读性重构

选择一个已有测试，完成：

- 测试名描述行为；
- Arrange/Act/Assert 分段；
- 重复构造进入 helper/fixture；
- 关键业务断言留在测试正文；
- 失败时 pytest 输出能看出是哪条合同破坏。

## 完成记录模板

```markdown
### Lab X

- 日期：
- 我原来的理解：
- 实验结果：
- 失败原因：
- 修正后的理解：
- 保护的不变量：
- 是否需要进入主项目：
```

