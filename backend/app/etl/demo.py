"""开发期数据灌入：把 mock 股票写成真实数据库表。

用途：
- 没有 Tushare token 时也能验证 ETL/快照/榜单/K 线链路；
- 接入真实数据后，直接运行 `python -m app.etl.run --sync` 覆盖。
"""

from __future__ import annotations

import math
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    DailyBasic,
    DailyQuote,
    IntradaySnapshot,
    Security,
    StockDailySnapshot,
    TradingCalendar,
)
from app.etl.upsert import upsert_rows
from app.mock_data import MOCK_STOCKS, MOCK_TRADE_DATE

CHINA_TZ = timezone(timedelta(hours=8))
HISTORY_DAYS = 120


def _business_days(end: date, count: int) -> list[date]:
    days: list[date] = []
    current = end
    while len(days) < count:
        if current.weekday() < 5:
            days.append(current)
        current -= timedelta(days=1)
    return sorted(days)


def _dec(value: float | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(round(value, 4)))


async def seed_demo_data(db: AsyncSession) -> dict[str, int]:
    end_date = datetime.strptime(MOCK_TRADE_DATE, "%Y-%m-%d").date()
    days = _business_days(end_date, HISTORY_DAYS)

    security_rows = []
    quote_rows = []
    basic_rows = []
    intraday_rows = []
    snapshot_rows = []
    calendar_rows = []
    snapshot_id = str(uuid.uuid4())

    for index, day in enumerate(days):
        if index == 0:
            prev_date = None
        else:
            prev_date = days[index - 1]
        next_date = days[index + 1] if index + 1 < len(days) else None
        for exchange in ("SH", "SZ"):
            calendar_rows.append(
                {
                    "exchange": exchange,
                    "trade_date": day,
                    "is_open": True,
                    "prev_trade_date": prev_date,
                    "next_trade_date": next_date,
                }
            )

    for stock_index, stock in enumerate(MOCK_STOCKS):
        base = float(stock["latest_price"])
        series: list[tuple[date, float]] = []
        for index, day in enumerate(days):
            progress = index / max(1, len(days) - 1)
            wave = 1 + 0.035 * math.sin(index / 9 + stock_index)
            close = base * (0.82 + 0.18 * progress) * wave
            if index == len(days) - 1:
                close = base
            series.append((day, close))

        security_rows.append(
            {
                "symbol": stock["symbol"],
                "code": stock["code"],
                "name": stock["name"],
                "market": stock["market"],
                "board": stock["board"],
                "industry": None,
                "list_date": date(2010, 1, 1),
                "status": "listed",
                "is_st": stock["is_st"],
            }
        )

        previous_close: float | None = None
        for index, (day, close) in enumerate(series):
            open_price = close * (1 - 0.004 * math.sin(index / 5 + stock_index))
            high = max(open_price, close) * 1.012
            low = min(open_price, close) * 0.988
            amount = float(stock["amount"]) * (0.7 + 0.3 * index / max(1, len(series) - 1))
            volume = int(amount / max(close, 0.01))
            pct_chg = (
                (close / previous_close - 1) * 100 if previous_close else 0.0
            )
            if index == len(series) - 1:
                pct_chg = float(stock["pct_chg"])

            quote_rows.append(
                {
                    "symbol": stock["symbol"],
                    "trade_date": day,
                    "open": _dec(open_price),
                    "high": _dec(high),
                    "low": _dec(low),
                    "close": _dec(close),
                    "pre_close": _dec(previous_close),
                    "volume": volume,
                    "amount": _dec(amount),
                    "pct_chg": _dec(pct_chg),
                    "turnover_rate": _dec(stock["turnover_rate"]),
                    "adj_factor": Decimal(1),
                    "source": "mock",
                }
            )
            previous_close = close

        basic_rows.append(
            {
                "symbol": stock["symbol"],
                "trade_date": end_date,
                "total_mv": _dec(stock["total_mv"]),
                "circ_mv": _dec(stock["total_mv"] * 0.8),
                "turnover_rate": _dec(stock["turnover_rate"]),
                "pe_ttm": _dec(stock["pe_ttm"]),
                "pb": _dec(stock["pb"]),
                "source": "mock",
            }
        )

        pre_close = base / (1 + float(stock["pct_chg"]) / 100)
        intraday_rows.append(
            {
                "trade_date": end_date,
                "symbol": stock["symbol"],
                "price_time": datetime(2026, 12, 10, 14, 31, tzinfo=CHINA_TZ),
                "latest_price": _dec(base),
                "pre_close": _dec(pre_close),
                "pct_chg": _dec(stock["pct_chg"]),
                "volume": int(float(stock["amount"]) / max(base, 0.01)),
                "amount": _dec(stock["amount"]),
                "quote_level": "minute",
                "source": "mock",
            }
        )

        closes = [value for _, value in series]
        ret_5d = (
            (closes[-1] / closes[-6] - 1) * 100 if len(closes) >= 6 else None
        )
        ret_20d = (
            (closes[-1] / closes[-21] - 1) * 100 if len(closes) >= 21 else None
        )
        missing_fields = [
            field
            for field, value in {
                "pe_ttm": stock["pe_ttm"],
                "roe": stock["roe"],
                "revenue_yoy": stock["revenue_yoy"],
                "net_profit_yoy": stock["net_profit_yoy"],
            }.items()
            if value is None
        ]
        snapshot_rows.append(
            {
                "trade_date": end_date,
                "symbol": stock["symbol"],
                "snapshot_id": snapshot_id,
                "market": stock["market"],
                "board": stock["board"],
                "name": stock["name"],
                "trade_status": "trading",
                "is_st": stock["is_st"],
                "price_date": end_date,
                "close": _dec(base),
                "pct_chg": _dec(stock["pct_chg"]),
                "ret_5d": _dec(ret_5d),
                "ret_20d": _dec(ret_20d),
                "amount": _dec(stock["amount"]),
                "total_mv": _dec(stock["total_mv"]),
                "circ_mv": _dec(stock["total_mv"] * 0.8),
                "turnover_rate": _dec(stock["turnover_rate"]),
                "pe_ttm": _dec(stock["pe_ttm"]),
                "pb": _dec(stock["pb"]),
                "roe": _dec(stock["roe"]),
                "revenue_yoy": _dec(stock["revenue_yoy"]),
                "net_profit_yoy": _dec(stock["net_profit_yoy"]),
                "missing_fields": missing_fields,
                "source": "mock",
            }
        )

    counts = {
        "securities": await upsert_rows(db, Security, security_rows, ["symbol"]),
        "calendar": await upsert_rows(
            db, TradingCalendar, calendar_rows, ["exchange", "trade_date"]
        ),
        "quotes": await upsert_rows(
            db, DailyQuote, quote_rows, ["symbol", "trade_date"]
        ),
        "basics": await upsert_rows(
            db, DailyBasic, basic_rows, ["symbol", "trade_date"]
        ),
        "intraday": await upsert_rows(
            db, IntradaySnapshot, intraday_rows, ["trade_date", "symbol"]
        ),
        "snapshot": await upsert_rows(
            db, StockDailySnapshot, snapshot_rows, ["trade_date", "symbol"]
        ),
    }
    return counts
