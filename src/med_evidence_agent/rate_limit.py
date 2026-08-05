"""可注入时钟、FIFO 且可取消的进程内异步请求限速。"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from typing import Protocol


class AsyncClock(Protocol):
    """限速器使用的单调时钟合同。"""

    def monotonic(self) -> float:
        """返回单调递增的秒数。"""

    async def sleep(self, delay: float) -> None:
        """异步等待指定秒数。"""


class SystemAsyncClock:
    """生产路径使用的单调时钟。"""

    def monotonic(self) -> float:
        return time.monotonic()

    async def sleep(self, delay: float) -> None:
        await asyncio.sleep(delay)


class AsyncSlidingWindowRateLimiter:
    """按到达顺序授予固定滑动窗口内的请求配额。

    只有队首等待者会等待下一个窗口边界。等待期间取消会把该等待者从
    FIFO 队列移除；只有实际获得许可的调用才会写入滑动窗口。
    """

    def __init__(
        self,
        *,
        max_requests: int,
        window_seconds: float,
        clock: AsyncClock | None = None,
    ) -> None:
        if max_requests < 1:
            raise ValueError("max_requests 必须大于 0")
        if window_seconds <= 0:
            raise ValueError("window_seconds 必须大于 0")

        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock or SystemAsyncClock()
        self._condition = asyncio.Condition()
        self._admitted_at: deque[float] = deque()
        self._waiters: deque[object] = deque()

    async def acquire(self) -> None:
        """等待并取得一次请求许可。"""
        waiter = object()
        async with self._condition:
            self._waiters.append(waiter)

        try:
            while True:
                async with self._condition:
                    if self._waiters[0] is not waiter:
                        await self._condition.wait()
                        continue

                    now = self._clock.monotonic()
                    self._discard_expired(now)
                    if len(self._admitted_at) < self.max_requests:
                        self._waiters.popleft()
                        self._admitted_at.append(now)
                        self._condition.notify_all()
                        return

                    delay = self.window_seconds - (now - self._admitted_at[0])

                await self._clock.sleep(max(delay, 0.0))
        except BaseException:
            await self._remove_waiter(waiter)
            raise

    def _discard_expired(self, now: float) -> None:
        while self._admitted_at and now - self._admitted_at[0] >= self.window_seconds:
            self._admitted_at.popleft()

    async def _remove_waiter(self, waiter: object) -> None:
        async with self._condition:
            try:
                self._waiters.remove(waiter)
            except ValueError:
                return
            self._condition.notify_all()
