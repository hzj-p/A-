"""轻量限流：优先 Redis，多进程一致；Redis 不可用时退回进程内。

生产多 worker 部署必须配置 Redis，否则每个进程各自计数。
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

_memory: dict[str, deque[float]] = defaultdict(deque)
_memory_lock = asyncio.Lock()
_redis_client: Any = None
_redis_failed = False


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


async def _hit_memory(key: str, limit: int, window: int) -> tuple[bool, int]:
    now = time.monotonic()
    async with _memory_lock:
        bucket = _memory[key]
        while bucket and bucket[0] <= now - window:
            bucket.popleft()
        if len(bucket) >= limit:
            retry = max(1, int(bucket[0] + window - now))
            return False, retry
        bucket.append(now)
        return True, 0


async def hit_rate_limit(
    key: str, limit: int, window: int = 60
) -> tuple[bool, int, int]:
    client = await _redis()
    if client is not None:
        try:
            redis_key = f"ratelimit:{key}:{int(time.time() // window)}"
            count = await client.incr(redis_key)
            if count == 1:
                await client.expire(redis_key, window + 1)
            return count <= limit, max(0, window - (int(time.time()) % window)), limit
        except Exception:
            # Redis 瞬断时放行，避免把业务打死；同时退回内存计数。
            pass
    allowed, retry = await _hit_memory(key, limit, window)
    return allowed, retry, limit


def client_ip(request: Request) -> str:
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if (
            not settings.rate_limit_enabled
            or not request.url.path.startswith(settings.api_prefix)
            or request.url.path.startswith(f"{settings.api_prefix}/health")
        ):
            return await call_next(request)

        path = request.url.path
        if path == f"{settings.api_prefix}/auth/login":
            limit = settings.rate_limit_login_per_minute
            scope = "login"
        elif path == f"{settings.api_prefix}/chat":
            limit = settings.rate_limit_chat_per_minute
            scope = "chat"
        elif path.endswith("/export"):
            limit = settings.rate_limit_export_per_minute
            scope = "export"
        else:
            limit = settings.rate_limit_default_per_minute
            scope = "default"

        allowed, retry, effective_limit = await hit_rate_limit(
            f"{scope}:{client_ip(request)}", limit
        )
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": {
                        "code": "rate_limited",
                        "message": "请求过于频繁，请稍后再试",
                    }
                },
                headers={
                    "Retry-After": str(retry),
                    "X-RateLimit-Limit": str(effective_limit),
                },
            )
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(effective_limit)
        return response
