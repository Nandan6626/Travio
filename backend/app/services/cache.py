import asyncio
from collections import OrderedDict
from collections.abc import Callable
import time
from typing import Any


class TTLCache:
    """Async-safe in-memory LRU cache with per-entry TTL expiration."""

    def __init__(
        self,
        maxsize: int = 500,
        ttl: float = 900.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.maxsize = max(1, maxsize)
        self.ttl = ttl
        self.clock = clock
        self._items: OrderedDict[Any, tuple[float, Any]] = OrderedDict()
        self._lock = asyncio.Lock()

    async def get(self, key: Any) -> Any | None:
        """Return cached value if present and unexpired, else None."""
        async with self._lock:
            entry = self._items.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if self.clock() >= expires_at:
                del self._items[key]
                return None
            self._items.move_to_end(key)
            return value

    async def set(self, key: Any, value: Any, ttl: float | None = None) -> None:
        """Store a value with TTL and evict the oldest entry when full."""
        ttl_value = self.ttl if ttl is None else ttl
        expires_at = self.clock() + ttl_value
        async with self._lock:
            if key in self._items:
                self._items.move_to_end(key)
            self._items[key] = (expires_at, value)
            while len(self._items) > self.maxsize:
                self._items.popitem(last=False)

    async def clear(self) -> None:
        """Remove all cached entries."""
        async with self._lock:
            self._items.clear()
