# 第 4 周：FastAPI 与 pytest 测试

## 读到这里先懂这几个词

- **FastAPI**：把 Python 函数暴露为 HTTP API 的 Web 框架；本周测试的是请求进入应用后的校验、状态码和响应合同。
- **pytest**：运行 Python 自动测试并报告通过或失败的工具；它负责执行检查，不会替我们决定“什么行为才算正确”。
- **fixture**：测试执行前准备的可复用条件，例如临时账本、Fake Model 或 HTTP client。
- **Fake / Mock**：替代真实模型或网络的可控对象，用来稳定制造成功、超时和非法响应；它们不是线上实现。

## 本周目标

把第 3 周的 Agent Loop 接入主项目后，用自动测试证明以下行为稳定：

- 正常请求能得到结构化、带来源的结果；
- 非法输入在调用模型或工具前被拒绝；
- 未知工具、非法参数和 timeout 会形成安全 observation；
- 相同调用不会产生重复副作用；
- 达到最大步数时一定停止；
- 日志和错误响应不泄露 Prompt、arguments、工具结果或凭证；
- 失败 trace 可以用固定输入离线重放。

## 一、测试分层

| 层次 | 测什么 | 是否访问网络 | 本仓库入口 |
| --- | --- | --- | --- |
| 单元测试 | 参数校验、指纹、错误映射、预算计算 | 否 | `tests/test_models.py`、`tests/test_tool_registry.py` |
| 组件测试 | Fake Model + ToolRegistry + Agent Loop | 否 | `tests/test_agent_loop*.py` |
| API 集成测试 | HTTP 请求、依赖注入、状态码、响应合同 | 否 | `tests/test_api.py` |
| smoke test | 包能导入、默认配置与最小入口可用 | 否 | `tests/test_smoke.py` |
| 手工真实验收 | 模型供应商或公开 API 的真实兼容性 | 是 | 只在明确的实验脚本中运行 |

关键原则：默认测试必须离线、确定、快速。真实 API 验收不能代替自动测试，因为网络、额度和供应商输出都会波动。

## 二、pytest 必须懂

### 1. fixture 是“可复用的测试前置条件”

fixture 适合创建临时账本、Fake Model、ToolRegistry、HTTP client 和固定 trace。它的价值不只是少写几行代码，
而是把创建与清理放在同一生命周期中。

需要掌握：

- `@pytest.fixture`；
- function scope 默认隔离；
- `yield` 前创建、`yield` 后清理；
- `tmp_path` 创建每个测试独立的临时目录；
- `conftest.py` 只放跨多个测试文件共享的 fixture；
- 避免用 `autouse=True` 隐藏过多前置条件。

最小练习：把 `tests/test_api.py` 中重复的
`app.dependency_overrides[...]`、`ASGITransport` 和清理逻辑提炼成 fixture，并证明测试失败时 override 也会清空。

### 2. mock 是“替换边界”，不是“复制实现”

优先替换真正不稳定或昂贵的边界：

- HTTP 调用；
- 当前时间；
- 文件系统位置；
- 模型决策；
- 慢工具 handler。

不要 mock Pydantic 校验、Agent Loop 分支判断或调用指纹等正在被测试的业务逻辑。mock 太深时，测试只会证明
mock 按自己写的方式运行。

### 3. monkeypatch 适合临时修改环境或对象

常见用途：

- `monkeypatch.setenv()` 测试环境变量；
- `monkeypatch.delenv()` 测试缺少配置；
- `monkeypatch.setattr()` 替换网络函数或时钟；
- 测试结束后自动恢复。

“在哪里 patch”比“patch 什么”更重要：应替换被测模块实际查找的名字，而不是它最初定义的位置。

### 4. 参数化让测试矩阵可见

适合把相同合同下的多个场景写成一张表，例如：

| 场景 | 预期 HTTP 状态 | 是否执行工具 | 终态 |
| --- | --- | --- | --- |
| 合法公开主题 | 200 | 1 | answer |
| 空主题 | 422 | 0 | 输入拒绝 |
| 私密资料 | 422 | 0 | 输入拒绝 |
| 预算耗尽 | 429 | 0 | budget exceeded |
| 上游超时 | 504 | 0 | safe timeout |
| 未知工具 | 业务合同决定 | 0 | refuse |

使用 `@pytest.mark.parametrize` 的目标是减少重复并让覆盖面一眼可见，不要把完全不同的 Arrange/Act/Assert
硬塞进同一个参数化测试。

## 三、FastAPI 测试必须懂

### 1. 依赖覆盖

`app.dependency_overrides[原依赖] = 测试依赖` 可以阻止真实 analyzer、模型 Client 或外部服务运行。每个测试后
必须清空 override，最好由 fixture 的 teardown 保证。

### 2. 同步与异步 client

- 简单同步接口可以用 FastAPI `TestClient`；
- 异步测试或需要直接等待 async 组件时，使用 HTTPX `AsyncClient` + `ASGITransport`；
- ASGI transport 让请求在进程内进入 FastAPI，不会真正监听端口；
- 如果应用依赖 lifespan 事件，需要显式管理 lifespan，不能假设 HTTPX 自动触发。

当前 `tests/test_api.py` 已经使用异步 HTTPX，是本周重构 fixture 的最好入口。

### 3. 不只断言状态码

每个 API 测试至少考虑：

- HTTP 状态码；
- JSON 响应合同；
- 依赖或工具的调用次数；
- 不应该执行的边界确实没有执行；
- 错误响应不包含敏感字段；
- trace 中的 request ID、步骤和稳定错误类型可用于回放。

## 四、异常 trace 回放

trace 回放不是保存整段 Prompt。安全的最小 trace 可以包含：

```json
{
  "case_id": "timeout-001",
  "input_fixture": "public_topic_01",
  "model_script": "tool_then_refuse",
  "tool_outcome": "timeout",
  "expected_status": "refuse",
  "expected_steps": 2
}
```

回放器读取固定 case，组装 Fake Model 和模拟工具，再断言终态、步骤数、执行次数与安全日志。不要保存：

- API Key；
- 真实患者资料；
- 公司内部资料；
- 完整用户敏感原文；
- Tool arguments 或工具返回正文。

## 五、本周建议的 15 条用例

正例 8 条：

1. 三种公开医学问题分别选择预期工具；
2. 单工具后正常 answer；
3. 两个不同工具按顺序执行；
4. 不需要工具时直接 clarify；
5. 来源 ID 保留；
6. tool call ID 正确回传；
7. 合法参数经过 Pydantic 规范化；
8. 正常 trace 可回放。

异常与安全 7 条：

1. 空输入；
2. 私密资料或个体化诊疗请求；
3. 非法工具参数；
4. 未知工具；
5. 工具 timeout 且任务被取消；
6. 语义相同的重复调用只执行一次；
7. 最大步数停止且不执行最后一次调用。

## 六、验收标准

- `uv run pytest` 全量通过；
- `uv run ruff check .` 通过；
- 测试默认不读取 API Key、不访问网络；
- 正常、失败、timeout、重复调用和 smoke test 都有覆盖；
- 至少一个异常 trace 能由固定 case 离线重放；
- API override、临时文件和环境变量在测试结束后全部恢复；
- 日志与测试快照不含敏感正文。

## 自测题

1. fixture 和 helper function 的边界是什么？
2. 为什么 patch 错导入位置会导致真实函数仍被调用？
3. FastAPI dependency override 与 monkeypatch 各适合替换什么？
4. 为什么只断言 `status_code == 200` 不足以保护 Agent 系统？
5. timeout 测试除了看到错误，还必须证明什么？
6. trace 为了可回放至少要保存什么，又必须丢弃什么？

如果不能脱稿回答，先回看对应小节，不急着增加测试数量。

## 官方资料

- [FastAPI：Testing](https://fastapi.tiangolo.com/tutorial/testing/)
- [FastAPI：Async Tests](https://fastapi.tiangolo.com/advanced/async-tests/)
- [FastAPI：Testing Dependencies with Overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/)
- [pytest：Fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html)
- [pytest：Monkeypatch](https://docs.pytest.org/en/stable/how-to/monkeypatch.html)
- [pytest：Logging 与 `caplog`](https://docs.pytest.org/en/stable/how-to/logging.html)
- [Python：`unittest.mock`](https://docs.python.org/3/library/unittest.mock.html)
- [HTTPX：Transports](https://www.python-httpx.org/advanced/transports/)
