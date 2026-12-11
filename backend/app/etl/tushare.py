"""Tushare Pro 客户端与日终同步。

Tushare 用 HTTP POST 调用，避免额外 SDK 依赖：
POST http://api.tushare.pro
{"api_name": "daily", "token": "...", "params": {...}, "fields": "..."}
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import (
    DailyBasic,
    DailyQuote,
    Security,
    TradingCalendar,
)
from app.etl.snapshot import build_snapshot_for_date
from app.etl.upsert import upsert_rows

TUSHARE_URL = "http://api.tushare.pro"


class TushareError(RuntimeError):
    pass


class TushareClient:
    def __init__(self, token: str | None = None):
        self.token = token if token is not None else settings.tushare_token
        if not self.token:
            raise TushareError(
                "缺少 TUSHARE_TOKEN。请在 backend/.env 中配置，或先用 python -m app.etl.run --demo 灌 mock 数据。"
            )

    async def call(
        self,
        api_name: str,
        params: dict[str, Any] | None = None,
        fields: str | None = None,
    ) -> list[dict[str, Any]]:
        payload = {
            "api_name": api_name,
            "token": self.token,
            "params": params or {},
            "fields": fields or "",
        }
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(TUSHARE_URL, json=payload)
            response.raise_for_status()
            body = response.json()

        if body.get("code") != 0:
            raise TushareError(f"Tushare {api_name} 失败: {body.get('msg')}")

        data = body.get("data") or {}
        names = data.get("fields") or []
        items = data.get("items") or []
        return [dict(zip(names, item)) for item in items]


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    text = str(value).replace("-", "")
    return datetime.strptime(text, "%Y%m%d").date()


def market_from_ts_code(ts_code: str) -> str:
    suffix = ts_code.split(".")[-1].upper()
    return {"SH": "SH", "SZ": "SZ", "BJ": "BJ"}.get(suffix, suffix)


def board_from_code(code: str) -> str:
    if code.startswith(("688", "689")):
        return "科创板"
    if code.startswith(("300", "301")):
        return "创业板"
    if code.startswith(("8", "4", "920")):
        return "北交所"
    return "主板"


async def sync_securities(db: AsyncSession, client: TushareClient) -> int:
    items = await client.call(
        "stock_basic",
        {"exchange": "", "list_status": "L"},
        "ts_code,symbol,name,area,industry,market,list_date,list_status",
    )
    rows = []
    for item in items:
        ts_code = item["ts_code"]
        code = str(item.get("symbol") or ts_code.split(".")[0])
        name = str(item.get("name") or "")
        rows.append(
            {
                "symbol": ts_code,
                "code": code,
                "name": name,
                "market": market_from_ts_code(ts_code),
                "board": board_from_code(code),
                "industry": item.get("industry"),
                "list_date": parse_date(item.get("list_date")),
                "status": "listed" if item.get("list_status") == "L" else "delisted",
                "is_st": "ST" in name.upper(),
            }
        )
    return await upsert_rows(db, Security, rows, ["symbol"])


async def sync_calendar(
    db: AsyncSession, client: TushareClient, start: date, end: date
) -> int:
    items = await client.call(
        "trade_cal",
        {
            "exchange": "SSE",
            "start_date": start.strftime("%Y%m%d"),
            "end_date": end.strftime("%Y%m%d"),
        },
        "exchange,cal_date,is_open,pretrade_date",
    )
    rows = []
    for item in items:
        trade_date = parse_date(item.get("cal_date"))
        if trade_date is None:
            continue
        rows.append(
            {
                "exchange": "SH",
                "trade_date": trade_date,
                "is_open": bool(item.get("is_open")),
                "prev_trade_date": parse_date(item.get("pretrade_date")),
                "next_trade_date": None,
            }
        )
    return await upsert_rows(
        db, TradingCalendar, rows, ["exchange", "trade_date"]
    )


def _decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    return Decimal(str(value))


async def sync_daily_for_date(
    db: AsyncSession,
    client: TushareClient,
    trade_date: date,
    build_snapshot: bool = True,
) -> dict[str, int]:
    date_text = trade_date.strftime("%Y%m%d")

    daily_items = await client.call(
        "daily",
        {"trade_date": date_text},
        "ts_code,trade_date,open,high,low,close,pre_close,pct_chg,vol,amount",
    )
    basic_items = await client.call(
        "daily_basic",
        {"trade_date": date_text},
        "ts_code,trade_date,total_mv,circ_mv,turnover_rate,pe_ttm,pb",
    )
    factor_items = await client.call(
        "adj_factor",
        {"trade_date": date_text},
        "ts_code,trade_date,adj_factor",
    )

    factors = {
        item["ts_code"]: _decimal(item.get("adj_factor")) for item in factor_items
    }

    quote_rows = []
    for item in daily_items:
        # Tushare daily: vol 单位为手（100 股），amount 单位为千元
        volume = item.get("vol")
        amount = item.get("amount")
        quote_rows.append(
            {
                "symbol": item["ts_code"],
                "trade_date": parse_date(item.get("trade_date")),
                "open": _decimal(item.get("open")),
                "high": _decimal(item.get("high")),
                "low": _decimal(item.get("low")),
                "close": _decimal(item.get("close")),
                "pre_close": _decimal(item.get("pre_close")),
                "volume": int(float(volume) * 100) if volume is not None else None,
                "amount": _decimal(amount) * 1000 if amount is not None else None,
                "pct_chg": _decimal(item.get("pct_chg")),
                "turnover_rate": None,
                "adj_factor": factors.get(item["ts_code"]),
                "source": "tushare",
            }
        )

    basic_rows = []
    for item in basic_items:
        # Tushare daily_basic: total_mv / circ_mv 单位为万元
        total_mv = _decimal(item.get("total_mv"))
        circ_mv = _decimal(item.get("circ_mv"))
        basic_rows.append(
            {
                "symbol": item["ts_code"],
                "trade_date": parse_date(item.get("trade_date")),
                "turnover_rate": _decimal(item.get("turnover_rate")),
                "total_mv": total_mv * 10000 if total_mv is not None else None,
                "circ_mv": circ_mv * 10000 if circ_mv is not None else None,
                "pe_ttm": _decimal(item.get("pe_ttm")),
                "pb": _decimal(item.get("pb")),
                "source": "tushare",
            }
        )

    quote_count = await upsert_rows(
        db, DailyQuote, quote_rows, ["symbol", "trade_date"]
    )
    basic_count = await upsert_rows(
        db, DailyBasic, basic_rows, ["symbol", "trade_date"]
    )
    snapshot_count = (
        await build_snapshot_for_date(db, trade_date, snapshot_source="tushare")
        if build_snapshot
        else 0
    )
    return {
        "quotes": quote_count,
        "basics": basic_count,
        "snapshot": snapshot_count,
    }


async def sync_range(
    db: AsyncSession,
    client: TushareClient,
    start: date,
    end: date,
) -> dict[str, int]:
    await sync_securities(db, client)
    await sync_calendar(db, client, start, end)

    dates = await client.call(
        "trade_cal",
        {
            "exchange": "SSE",
            "start_date": start.strftime("%Y%m%d"),
            "end_date": end.strftime("%Y%m%d"),
            "is_open": "1",
        },
        "cal_date",
    )
    totals = {"quotes": 0, "basics": 0, "snapshot": 0}
    synced_dates: list[date] = []
    for item in dates:
        trade_date = parse_date(item.get("cal_date"))
        if trade_date is None:
            continue
        counts = await sync_daily_for_date(
            db, client, trade_date, build_snapshot=False
        )
        for key, value in counts.items():
            totals[key] += value
        synced_dates.append(trade_date)
        # 简单限速，避免触发供应商频控
        await asyncio.sleep(0.4)

    # P0 先构建最新交易日快照；历史快照回填可以按日期单独调用
    if synced_dates:
        totals["snapshot"] = await build_snapshot_for_date(
            db, max(synced_dates), snapshot_source="tushare"
        )
    return totals
