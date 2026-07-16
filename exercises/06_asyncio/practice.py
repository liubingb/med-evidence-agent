"""06 asyncio：并发执行模拟工具，并处理超时、失败和并发限制。"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass(slots=True)
class ToolResult:
    """统一表示工具成功、超时或失败，调用方不用猜异常格式。"""

    name: str
    status: str
    data: str | None = None
    error: str | None = None


async def simulated_tool(name: str, *, delay: float, should_fail: bool = False) -> str:
    """模拟 I/O 工具。

    ``asyncio.sleep`` 不阻塞整个线程；等待时事件循环可以运行其他协程。
    """

    await asyncio.sleep(delay)
    if should_fail:
        raise RuntimeError(f"{name} 模拟失败")
    return f"{name} 返回公开模拟结果"


async def run_tool_safely(
    name: str,
    *,
    delay: float,
    timeout_seconds: float,
    semaphore: asyncio.Semaphore,
    should_fail: bool = False,
) -> ToolResult:
    """限制并发，并把超时和失败转换成明确结果。"""

    # semaphore 控制同时运行的工具数，避免瞬间压垮外部服务。
    async with semaphore:
        try:
            # asyncio.timeout 到期后会取消内部等待，并抛出 TimeoutError。
            async with asyncio.timeout(timeout_seconds):
                data = await simulated_tool(name, delay=delay, should_fail=should_fail)
                return ToolResult(name=name, status="success", data=data)
        except TimeoutError:
            return ToolResult(name=name, status="timeout", error="超过单工具时间预算")
        except RuntimeError as error:
            return ToolResult(name=name, status="error", error=str(error))


async def run_tools() -> list[ToolResult]:
    """TaskGroup 等待同组任务结束；每个任务内部已处理自己的预期异常。"""

    semaphore = asyncio.Semaphore(2)
    specifications = [
        {"name": "search_guidelines", "delay": 0.05, "timeout_seconds": 0.2},
        {"name": "search_trials", "delay": 0.3, "timeout_seconds": 0.1},
        {
            "name": "get_source_metadata",
            "delay": 0.05,
            "timeout_seconds": 0.2,
            "should_fail": True,
        },
        {"name": "search_papers", "delay": 0.05, "timeout_seconds": 0.2},
    ]

    tasks: list[asyncio.Task[ToolResult]] = []
    async with asyncio.TaskGroup() as task_group:
        for specification in specifications:
            task = task_group.create_task(run_tool_safely(semaphore=semaphore, **specification))
            tasks.append(task)

    return [task.result() for task in tasks]


async def main() -> None:
    results = await run_tools()
    for result in results:
        print(
            f"{result.name:<22} status={result.status:<7} "
            f"data={result.data!r} error={result.error!r}"
        )


if __name__ == "__main__":
    asyncio.run(main())
