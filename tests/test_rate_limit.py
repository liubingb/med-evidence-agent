import asyncio
from dataclasses import dataclass, field

import pytest

from med_evidence_agent.rate_limit import AsyncSlidingWindowRateLimiter


@dataclass
class ManualClock:
    current: float = 0.0
    sleepers: list[tuple[float, asyncio.Future[None]]] = field(default_factory=list)

    def monotonic(self) -> float:
        return self.current

    async def sleep(self, delay: float) -> None:
        future = asyncio.get_running_loop().create_future()
        sleeper = (self.current + delay, future)
        self.sleepers.append(sleeper)
        try:
            await future
        finally:
            self.sleepers.remove(sleeper)

    def advance(self, seconds: float) -> None:
        self.current += seconds
        for deadline, future in tuple(self.sleepers):
            if deadline <= self.current and not future.done():
                future.set_result(None)


async def _settle() -> None:
    for _ in range(10):
        await asyncio.sleep(0)


async def test_sliding_window_admits_at_most_three_requests_in_fifo_order() -> None:
    clock = ManualClock()
    limiter = AsyncSlidingWindowRateLimiter(
        max_requests=3,
        window_seconds=1.0,
        clock=clock,
    )
    admitted: list[tuple[int, float]] = []

    async def worker(sequence: int) -> None:
        await limiter.acquire()
        admitted.append((sequence, clock.monotonic()))

    tasks: list[asyncio.Task[None]] = []
    for sequence in range(7):
        tasks.append(asyncio.create_task(worker(sequence)))
        await _settle()

    assert admitted == [(0, 0.0), (1, 0.0), (2, 0.0)]

    clock.advance(0.999)
    await _settle()
    assert admitted == [(0, 0.0), (1, 0.0), (2, 0.0)]

    clock.advance(0.001)
    await _settle()
    assert admitted == [
        (0, 0.0),
        (1, 0.0),
        (2, 0.0),
        (3, 1.0),
        (4, 1.0),
        (5, 1.0),
    ]

    clock.advance(1.0)
    await asyncio.gather(*tasks)
    assert admitted == [
        (0, 0.0),
        (1, 0.0),
        (2, 0.0),
        (3, 1.0),
        (4, 1.0),
        (5, 1.0),
        (6, 2.0),
    ]


async def test_cancelled_waiter_does_not_consume_quota_or_block_next_waiter() -> None:
    clock = ManualClock()
    limiter = AsyncSlidingWindowRateLimiter(
        max_requests=1,
        window_seconds=1.0,
        clock=clock,
    )

    await limiter.acquire()
    cancelled = asyncio.create_task(limiter.acquire())
    await _settle()
    next_waiter = asyncio.create_task(limiter.acquire())
    await _settle()

    cancelled.cancel()
    with pytest.raises(asyncio.CancelledError):
        await cancelled
    await _settle()

    clock.advance(1.0)
    await _settle()
    assert next_waiter.done() is True
    await next_waiter


@pytest.mark.parametrize(
    ("max_requests", "window_seconds"),
    [(0, 1.0), (1, 0.0), (1, -1.0)],
)
def test_rate_limiter_rejects_invalid_resource_boundaries(
    max_requests: int,
    window_seconds: float,
) -> None:
    with pytest.raises(ValueError):
        AsyncSlidingWindowRateLimiter(
            max_requests=max_requests,
            window_seconds=window_seconds,
        )
