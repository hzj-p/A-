"""后端分钟轮询 worker。

交易时段每 60 秒更新一组证券的 1 分钟 K 线和盘中最新快照。
默认取所有用户自选 + 市值前 N 只，可显式指定 --symbols。

用法：
    python -m app.etl.minute_poll                    # 常驻，交易时段轮询
    python -m app.etl.minute_poll --once --force     # 立即跑一轮，便于测试
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timedelta, timezone
from datetime import time as dtime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    DailyQuote,
    IntradaySnapshot,
    MinuteQuote,
    StockDailySnapshot,
    TradingCalendar,
    WatchlistItem,
)
from app.db.session import SessionLocal, init_db
from app.etl.minute import fetch_and_store_minute
from app.etl.upsert import upsert_rows
from app.services.alerts import evaluate_alerts
from app.services.ops import notify_ops

CHINA_TZ = timezone(timedelta(hours=8))


def now_china() -> datetime:
    return datetime.now(CHINA_TZ)


def is_trading_time(now: datetime | None = None) -> bool:
    current = now or now_china()
    if current.weekday() >= 5:
        return False
    clock = current.time()
    return (
        dtime(9, 30) <= clock <= dtime(11, 30)
        or dtime(13, 0) <= clock <= dtime(15, 0)
    )


async def is_trading_day(db: AsyncSession, day) -> bool:
    """有交易日历时以日历为准，没有则退回工作日判断。"""

    row = await db.get(TradingCalendar, ("SH", day))
    if row is not None:
        return bool(row.is_open)
    return day.weekday() < 5


async def resolve_symbols(
    db: AsyncSession,
    explicit: list[str] | None,
    top: int,
    max_symbols: int,
) -> list[str]:
    if explicit:
        return list(dict.fromkeys(explicit))[:max_symbols]

    symbols = list(
        (await db.scalars(select(WatchlistItem.symbol).distinct())).all()
    )

    latest = await db.scalar(select(func.max(StockDailySnapshot.trade_date)))
    if latest is not None:
        top_symbols = list(
            (
                await db.scalars(
                    select(StockDailySnapshot.symbol)
                    .where(StockDailySnapshot.trade_date == latest)
                    .order_by(StockDailySnapshot.total_mv.desc())
                    .limit(top)
                )
            ).all()
        )
        symbols.extend(top_symbols)

    return list(dict.fromkeys(symbols))[:max_symbols]


async def update_intraday_snapshot(db: AsyncSession, symbol: str) -> None:
    latest_bar = await db.scalar(
        select(MinuteQuote)
        .where(MinuteQuote.symbol == symbol)
        .order_by(MinuteQuote.bar_time.desc())
        .limit(1)
    )
    if latest_bar is None or latest_bar.close is None:
        return

    trade_date = latest_bar.trade_date
    existing = await db.get(
        IntradaySnapshot, (trade_date, symbol)
    )
    pre_close: Decimal | None = existing.pre_close if existing else None
    if pre_close is None:
        daily = await db.scalar(
            select(DailyQuote).where(
                DailyQuote.symbol == symbol,
                DailyQuote.trade_date == trade_date,
            )
        )
        if daily is not None:
            pre_close = daily.pre_close or daily.close

    pct_chg = None
    if pre_close is not None and pre_close != 0:
        pct_chg = (latest_bar.close / pre_close - Decimal(1)) * Decimal(100)
    elif existing is not None:
        pct_chg = existing.pct_chg

    await upsert_rows(
        db,
        IntradaySnapshot,
        [
            {
                "trade_date": trade_date,
                "symbol": symbol,
                "price_time": latest_bar.bar_time,
                "latest_price": latest_bar.close,
                "pre_close": pre_close,
                "pct_chg": pct_chg,
                "volume": latest_bar.volume,
                "amount": latest_bar.amount,
                "quote_level": "minute",
                "source": "sina",
            }
        ],
        ["trade_date", "symbol"],
    )


async def poll_once(
    db: AsyncSession,
    explicit: list[str] | None,
    top: int,
    max_symbols: int,
) -> int:
    symbols = await resolve_symbols(db, explicit, top, max_symbols)
    if not symbols:
        print(f"{now_china():%H:%M:%S} 没有可轮询的证券")
        return 0

    print(f"{now_china():%H:%M:%S} 开始轮询 {len(symbols)} 只")
    for index, symbol in enumerate(symbols, start=1):
        try:
            count = await fetch_and_store_minute(
                db, symbol, days=1, tail=3
            )
            await update_intraday_snapshot(db, symbol)
            print(
                f"  [{index}/{len(symbols)}] {symbol} "
                f"bars={count}"
            )
        except Exception as exc:
            print(f"  [{index}/{len(symbols)}] {symbol} 失败: {exc}")
        await asyncio.sleep(0.2)

    triggered = await evaluate_alerts(db)
    if triggered:
        print(f"  触发提醒 {len(triggered)} 条")
        await notify_ops(
            "info",
            "价格提醒触发",
            f"本轮触发 {len(triggered)} 条提醒",
            {"alerts": triggered},
        )
    return len(symbols)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="分钟行情轮询 worker")
    parser.add_argument(
        "--symbols",
        default=None,
        help="逗号分隔的证券列表；不填则用自选 + 市值前 N",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=20,
        help="自选之外补多少只市值靠前的证券，默认 20",
    )
    parser.add_argument(
        "--max-symbols",
        type=int,
        default=50,
        help="单轮最多轮询多少只，默认 50",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="轮询间隔秒数，默认 60",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="只跑一轮",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="非交易时段也执行",
    )
    return parser


async def main(args: argparse.Namespace) -> None:
    await init_db()
    explicit = None
    if args.symbols:
        explicit = [
            item.strip().upper()
            for item in args.symbols.split(",")
            if item.strip()
        ]

    while True:
        current = now_china()
        async with SessionLocal() as db:
            trading_day = await is_trading_day(db, current.date())
            if args.force or (trading_day and is_trading_time(current)):
                await poll_once(
                    db,
                    explicit=explicit,
                    top=args.top,
                    max_symbols=args.max_symbols,
                )
            else:
                print(f"{current:%H:%M:%S} 非交易时段，等待下一轮")

        if args.once:
            return
        await asyncio.sleep(max(10, args.interval))


if __name__ == "__main__":
    try:
        asyncio.run(main(build_parser().parse_args()))
    except KeyboardInterrupt:
        print("分钟轮询已停止")
