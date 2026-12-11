"""进程内 QueryPlan 缓存。

同一问句 + 同一交易日 + 同一上一轮上下文，直接复用解析结果。
多 worker 部署时每个进程各有一份；需要跨进程共享时再换 Redis。
"""

from __future__ import annotations

import copy
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any


@dataclass
class CacheEntry:
    plan: dict[str, Any]
    expires_at: float


class PlanCache:
    def __init__(self, max_size: int = 500, ttl_seconds: int = 3600):
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self._data: OrderedDict[str, CacheEntry] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> dict[str, Any] | None:
        entry = self._data.get(key)
        if entry is None:
            self.misses += 1
            return None
        if entry.expires_at <= time.monotonic():
            self._data.pop(key, None)
            self.misses += 1
            return None
        self._data.move_to_end(key)
        self.hits += 1
        return copy.deepcopy(entry.plan)

    def set(self, key: str, plan: dict[str, Any]) -> None:
        self._data[key] = CacheEntry(
            plan=copy.deepcopy(plan),
            expires_at=time.monotonic() + self.ttl_seconds,
        )
        self._data.move_to_end(key)
        while len(self._data) > self.max_size:
            self._data.popitem(last=False)

    def stats(self) -> dict[str, int]:
        total = self.hits + self.misses
        return {
            "size": len(self._data),
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(self.hits / total, 4) if total else 0,
        }


plan_cache = PlanCache()
