# 第 4 周答案、排错与口述复盘

## 原理课思考题答案

### 1. 最终 refuse 为什么仍可能测试失败？

因为终态正确不代表过程安全。模型可能先执行了未知工具、重复产生副作用，或者把敏感 arguments 写入日志，最后才
refuse。Agent 测试必须同时检查终态和过程不变量。

### 2. 为什么同时断言执行计数和 calls？

两个值可能来自不同层。`tool_execution_count` 是 Loop 对执行尝试的记录，`calls` 是 handler 实际收到的调用。
同时断言可以发现内部计数与真实交互不一致。例如 Loop 错误增加了计数但 registry 在校验前拒绝，或 handler
执行了但计数漏记。

### 3. session scope 复用 ScriptedModel 有什么风险？

它保存当前位置、调用次数和收到的消息。多个测试复用会导致脚本被前一个测试消费、消息泄漏以及顺序相关失败。

### 4. 为什么 error observation 不保存原始 arguments？

arguments 由模型生成，可能包含用户原文、敏感信息或恶意内容。错误恢复只需要稳定状态、工具名、错误类型和有限
元数据，不需要回传完整失败输入。

### 5. 真实模型测试能稳定断言什么？

可以断言 HTTP/协议结构、schema 可解析、工具名在白名单、步数上限、usage 存在和安全字段。不能稳定断言整段
自然语言完全一致、Token 数固定或每次措辞相同。

## 实验关键答案

### Lab 1 的 fixture 结构

一种安全设计：

```python
@pytest.fixture
def analyzer_override():
    def install(analyzer: object) -> None:
        app.dependency_overrides[get_analyzer] = lambda: analyzer

    yield install
    app.dependency_overrides.clear()


@pytest.fixture
async def api_client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        yield client
```

把“安装哪个 analyzer”和“创建 HTTP client”分开，测试可以自由组合。teardown 后直接断言 override 字典为空，
不要为了证明清理而允许真实依赖运行。

### Lab 4 的等价判断

一般建议：

- 字段顺序不同：重复；
- JSON 空格不同：重复；
- 默认值显式与隐式：通过 Pydantic 规范化后重复；
- query 内容不同：不重复；
- 工具名不同：不重复。

大小写、Unicode 正规化、查询前后空格是否等价，应由参数模型和业务合同决定，不应由 fingerprint 层暗自更改。

### Lab 6 的边界

- `max_model_turns=1` 且首轮 answer：成功；
- 首轮 tool call：如果规则是不在最后允许新工具执行，则直接 max steps；如果允许执行但不再询问模型，会缺少
  正常终态，因此通常不应执行；
- 恰好最后一轮 answer：成功；
- 最后一轮仍 tool call：不执行并返回 max steps；
- 0 或负数：构造时立即校验失败，避免产生含糊运行结果。

## 常见失败排查

### 测试单独运行通过，全量运行失败

优先检查：

- 全局 `app.dependency_overrides` 未清理；
- 可变 list/dict fixture scope 太大；
- 环境变量未恢复；
- 多个测试共用同一临时文件；
- ScriptedModel 或 registry 被跨测试复用。

### timeout 测试偶发失败

优先检查：

- 测试依赖真实墙钟且时间差太小；
- handler 在第一次 `await` 前做了大量同步工作；
- 没有重新抛出 `CancelledError`；
- 事件记录发生在不确定的调度点；
- CI 机器负载改变了时序。

让测试同步点明确，timeout 与 handler delay 保持足够数量级差异，但总测试仍应快速。

### Mock 明明设置了却仍访问网络

通常 patch 了定义位置，而被测模块使用的是已经导入的本地名字。例如：

```python
# app.py
from provider import send


def run():
    return send()
```

应 patch `app.send`，不是 `provider.send`。

### 测试断言过于脆弱

表现：

- 修改一句错误文案导致十几个测试失败；
- JSON key 顺序变化导致快照失败；
- 日志时间戳导致快照每次不同。

修正：

- 断言稳定枚举和结构字段；
- 将自然语言限制为少量必要条件；
- 对动态字段单独校验类型/格式；
- snapshot 前移除不可稳定字段。

## 技术复盘题与参考表达

### 1. 你如何测试一个会调用工具的 Agent？

> 我先定义过程不变量，例如未知工具和非法参数执行次数必须为零、重复调用最多执行一次、timeout 后协程必须取消、
> 最大步数后的工具不得执行。模型使用脚本化 Fake，工具使用可计数的异步 handler，API 层通过依赖覆盖替换真实
> analyzer。断言不仅看最终 answer/refuse，还看消息顺序、tool call ID、执行次数、来源 ID 和安全日志字段。

### 2. fixture、mock 和 dependency override 有什么区别？

> fixture 管理测试资源和生命周期；mock/stub/fake 替换或观察某个依赖边界；FastAPI dependency override 是
> 框架级替换依赖图的机制。实践中 fixture 常负责安装和清理 override，override 返回 stub analyzer，而 mock
> 用于验证 handler 是否被调用。

### 3. 如何测试 timeout？

> 我用一个在 await 点记录取消事件的慢 handler，加很短但稳定的测试 timeout。除了断言稳定 timeout 状态，还
> 断言 handler 已启动、收到 CancelledError、没有完成副作用，并检查 observation 和日志不包含 arguments。

### 4. 为什么不用真实模型跑所有测试？

> 真实模型输出、网络和费用不确定，会让回归慢且不稳定。默认回归用 Fake 验证我负责的协议和控制逻辑；真实调用
> 只做少量手工兼容性验收，断言 schema、白名单、安全边界和 usage 等稳定合同。

### 5. 什么是可回放 trace？

> 它不是保存整段 Prompt，而是保存安全的 case ID、固定输入引用、模型决策脚本、工具结果类别和预期终态。回放时
> 用安全 fixture 重建 Fake Model 与工具，从而稳定复现失败，同时避免把患者信息、arguments 或结果正文写入 trace。

## 60 秒本周总结

> 第 4 周的核心不是多写 pytest，而是把 Agent 的过程不变量变成自动证据。我把 API、Loop、工具和传输协议分层；
> 用 Stub/Fake/Mock 替代外部不确定性；验证终态、调用次数、消息顺序、取消行为和脱敏字段；再把异常场景保存成
> 安全固定 case 离线回放。这样 CI 绿色才真正意味着正常和失败路径都可控。
