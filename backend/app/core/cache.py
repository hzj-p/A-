"""轻量 JSON 缓存：优先 Redis，多 worker 共享；不可用时退回进程内。"""

from __future__ import annotations

import json
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.core.config import settings

_PREFIX = "astock:cache:v1:"
_memory: dict[str, tuple[float, str]] = {}
_redis_client: Any = None
_redis_failed = False
_stats = {"hits": 0, "misses": 0, "errors": 0}


async def _redis():
    global _redis_client, _redis_failed
    if _redis_client is not None or _redis_failed:
        return _redis_client
    try:
        from redis.asyncio import from_url

        client = from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        await client.ping()
        _redis_client = client
    except Exception:
        _redis_failed = True
    return _redis_client


async def cache_get(key: str) -> Any | None:
    if not settings.cache_enabled:
        return None
    full_key = _PREFIX + key
    client = await _redis()
    if client is not None:
        try:
            raw = await client.get(full_key)
        except Exception:
            _stats["errors"] += 1
            raw = None
        if raw is not None:
            _stats["hits"] += 1
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return None

    cached = _memory.get(full_key)
    if cached is not None and cached[0] > time.monotonic():
        _stats["hits"] += 1
        return json.loads(cached[1])
    _stats["misses"] += 1
    return None


async def cache_set(key: str, value: Any, ttl: int | None = None) -> None:
    if not settings.cache_enabled:
        return
    full_key = _PREFIX + key
    ttl = ttl or settings.cache_default_ttl
    try:
        raw = json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return

    client = await _redis()
    if client is not None:
        try:
            await client.set(full_key, raw, ex=ttl)
            return
        except Exception:
            _stats["errors"] += 1
    _memory[full_key] = (time.monotonic() + ttl, raw)


async def cached_json(
    key: str,
    ttl: int,
    loader: Callable[[], Awaitable[Any]],
) -> Any:
    cached = await cache_get(key)
    if cached is not None:
        return cached
    value = await loader()
    if value is not None:
        await cache_set(key, value, ttl)
    return value


async def cache_delete(prefix: str) -> int:
    """按前缀删除缓存，用于数据同步后主动失效。"""

    full_prefix = _PREFIX + prefix
    removed = 0
    for key in list(_memory):
        if key.startswith(full_prefix):
            _memory.pop(key, None)
            removed += 1
    client = await _redis()
    if client is not None:
        try:
            async for key in client.scan_iter(match=f"{full_prefix}*"):
                await client.delete(key)
                removed += 1
        except Exception:
            _stats["errors"] += 1
    return removed


def cache_stats() -> dict[str, int]:
    total = _stats["hits"] + _stats["misses"]
    return {
        **_stats,
        "hit_rate": round(_stats["hits"] / total, 4) if total else 0,
        "memory_entries": len(_memory),
    }
