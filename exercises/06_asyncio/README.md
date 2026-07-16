# 06 asyncio

目标：理解协程、`await`、Task、TaskGroup、timeout、取消和并发限制。

## 运行

```bash
uv run python exercises/06_asyncio/practice.py
```

## 重点

- `async def` 定义协程函数，调用后要 `await` 才真正等待结果。
- 异步主要提升 I/O 等待期间的利用率，不会自动加速 CPU 密集计算。
- `TaskGroup` 结构化管理一组并发任务。
- `asyncio.timeout()` 给每个外部调用设置时间预算。
- `Semaphore` 限制同时运行数量。
- 不要无限重试；超时、失败和成功应形成明确状态。

## 自己再练一下

1. 把并发限制从 2 改成 1，观察总耗时变化。
2. 在外层增加整个任务组的总超时。
3. 给超时工具增加一次有限重试，但第二次仍失败时必须停止。

验收：一个工具超时、一个工具失败时，其他工具仍能结束，程序不会永久挂起。
