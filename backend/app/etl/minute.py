"""分钟 K 线同步：新浪公开接口（原型用）。

按需拉单只股票最近 N 个交易日的 1 分钟 K 线，写入 minute_quotes。
不做全市场分钟线预拉，避免请求量和存储爆炸。
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import MinuteQuote, StockDailySnapshot
from app.etl.sina import HEADERS, SINA_KLINE_URL, _dec, symbol_to_sina
from app.etl.upsert import upsert_rows

CHINA_TZ = timezone(timedelta(hours=8))


async def fetch_minute_bars(
    symbol: str, days: int = 5
) -> list[dict[str, Any]]:
    sina_symbol = symbol_to_sina(symbol)
    datalen = max(240, min(days * 240, 1200))
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        response = await client.get(
            SINA_KLINE_URL,
            params={
                "symbol": sina_symbol,
                "scale": 1,
                "ma": "no",
                "datalen": datalen,
            },
            headers=HEADERS,
        )
        response.raise_for_status()
        data = response.json()
    return data if isinstance(data, list) else []


def _parse_bar_time(value: str) -> datetime | None:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=CHINA_TZ)
        except ValueError:
            continue
    return None


async def fetch_and_store_minute(
    db: AsyncSession,
    symbol: str,
    days: int = 5,
    tail: int | None = None,
) -> int:
    bars = await fetch_minute_bars(symbol, days=days)
    if not bars:
        return 0
    if tail is not None:
        bars = bars[-tail:]

    rows_by_key: dict[tuple[date, int, datetime], dict[str, Any]] = {}
    for bar in bars:
        bar_time = _parse_bar_time(str(bar.get("day") or ""))
        if bar_time is None:
            continue
        trade_date = bar_time.date()
        rows_by_key[(trade_date, 1, bar_time)] = {
            "trade_date": trade_date,
            "symbol": symbol.upper(),
            "period": 1,
            "bar_time": bar_time,
            "open": _dec(bar.get("open")),
            "high": _dec(bar.get("high")),
            "low": _dec(bar.get("low")),
            "close": _dec(bar.get("close")),
            "volume": int(_dec(bar.get("volume")) or 0),
            "amount": _dec(bar.get("amount")),
            "source": "sina",
        }

    if not rows_by_key:
        return 0
    return await upsert_rows(
        db,
        MinuteQuote,
        list(rows_by_key.values()),
        ["trade_date", "symbol", "period", "bar_time"],
    )


async def sync_minute_symbols(
    db: AsyncSession,
    symbols: list[str] | None = None,
    days: int = 5,
    limit: int = 20,
) -> dict[str, int]:
    if not symbols:
        latest = await db.scalar(
            select(func.max(StockDailySnapshot.trade_date))
        )
        if latest is None:
            return {"symbols": 0, "bars": 0}
        symbols = list(
            (
                await db.scalars(
                    select(StockDailySnapshot.symbol)
                    .where(StockDailySnapshot.trade_date == latest)
                    .order_by(StockDailySnapshot.total_mv.desc())
                    .limit(limit)
                )
            ).all()
        )

    total_bars = 0
    for index, symbol in enumerate(symbols, start=1):
        try:
            count = await fetch_and_store_minute(db, symbol, days=days)
            total_bars += count
            print(f"  [{index}/{len(symbols)}] {symbol}: {count} 根")
        except Exception as exc:
            print(f"  [{index}/{len(symbols)}] {symbol}: 失败 {exc}")
        await asyncio.sleep(0.2)

    return {"symbols": len(symbols), "bars": total_bars}
