"""简单 API 压测：固定并发请求，输出 p50/p95。

用法：
    python scripts/bench_api.py
    python scripts/bench_api.py --base http://127.0.0.1:8001 --requests 200
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import time

import httpx

ENDPOINTS = [
    ("overview", "/api/market/overview"),
    ("rankings", "/api/market/rankings?limit=20"),
    ("sectors", "/api/market/sectors"),
    ("industries", "/api/market/industries"),
    ("capital", "/api/market/capital"),
    ("announcements", "/api/announcements/search?page_size=5"),
]


async def measure(
    client: httpx.AsyncClient, name: str, path: str, total: int, concurrency: int
) -> dict:
    semaphore = asyncio.Semaphore(concurrency)
    latencies: list[float] = []
    errors = 0

    async def one() -> None:
        nonlocal errors
        async with semaphore:
            started = time.perf_counter()
            try:
                response = await client.get(path)
                if response.status_code >= 400:
                    errors += 1
            except httpx.HTTPError:
                errors += 1
            latencies.append((time.perf_counter() - started) * 1000)

    await asyncio.gather(*(one() for _ in range(total)))
    latencies.sort()
    p50 = statistics.median(latencies)
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
    return {
        "name": name,
        "requests": total,
        "errors": errors,
        "p50_ms": round(p50, 2),
        "p95_ms": round(p95, 2),
        "avg_ms": round(sum(latencies) / len(latencies), 2),
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="API 压测")
    parser.add_argument("--base", default="http://127.0.0.1:8001")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=20)
    args = parser.parse_args()

    async with httpx.AsyncClient(
        base_url=args.base, timeout=30, limits=httpx.Limits(
            max_connections=50, max_keepalive_connections=20
        )
    ) as client:
        # 先预热缓存
        for _, path in ENDPOINTS:
            await client.get(path)
        for name, path in ENDPOINTS:
            result = await measure(
                client, name, path, args.requests, args.concurrency
            )
            print(
                f"{name:14} p50={result['p50_ms']:7.2f}ms "
                f"p95={result['p95_ms']:7.2f}ms "
                f"avg={result['avg_ms']:7.2f}ms "
                f"errors={result['errors']}"
            )


if __name__ == "__main__":
    asyncio.run(main())
