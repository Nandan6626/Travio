import asyncio
from collections import deque
from collections.abc import Callable
import math
import time


class SlidingWindowLimiter:
    """Async-safe in-memory per-user sliding-window rate limiter."""

    def __init__(
        self,
        limit_per_minute: int = 30,
        window_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.limit_per_minute = max(1, limit_per_minute)
        self.window_seconds = window_seconds
        self.clock = clock
        self._buckets: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()

    async def check(
        self,
        key: str,
        limit: int | None = None,
    ) -> tuple[bool, int]:
        """Record a hit if under limit; otherwise return (False, retry_after_seconds)."""
        effective_limit = max(1, limit if limit is not None else self.limit_per_minute)
        now = self.clock()
        cutoff = now - self.window_seconds

        async with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= effective_limit:
                retry_after = max(
                    1,
                    math.ceil(self.window_seconds - (now - bucket[0])),
                )
                return False, retry_after

            bucket.append(now)
            return True, 0

    async def clear(self) -> None:
        """Clear all rate-limit tracking buckets."""
        async with self._lock:
            self._buckets.clear()
