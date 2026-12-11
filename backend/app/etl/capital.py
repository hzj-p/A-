"""资金面数据：融资融券与沪深港通（东方财富数据中心，原型用）。

- 融资融券：交易所每日披露个股融资余额、融券余额、融资净买入；
- 北向资金：北向每日净买入自 2024 年后不再披露，保留北向成交额；
- 北向持股：按季度披露的个股持股数量、市值与占比。

金额统一换算为元后入库。
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    MarginDetail,
    NorthboundFlow,
    NorthboundHolding,
    StockDailySnapshot,
)
from app.db.session import SessionLocal, init_db
from app.etl.snapshot import build_snapshot_for_date
from app.etl.upsert import upsert_rows

EASTMONEY_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://data.eastmoney.com/",
}
MUTUAL_TYPES = {
    "001": "沪股通",
    "003": "深股通",
    "005": "北向合计",
    "002": "港股通（沪）",
    "004": "港股通（深）",
    "006": "南向合计",
}
AMOUNT_UNIT = Decimal(1_000_000)


def _dec(value: Any) -> Decimal | None:
    if value in (None, "", "-", "--"):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _int(value: Any) -> int | None:
    if value in (None, "", "-", "--"):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _dedupe(
    rows: list[dict[str, Any]], keys: tuple[str, ...]
) -> list[dict[str, Any]]:
    unique: dict[tuple[Any, ...], dict[str, Any]] = {}
    for row in rows:
        unique[tuple(row[key] for key in keys)] = row
    return list(unique.values())


def _date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


async def _get_page(
    client: httpx.AsyncClient,
    report_name: str,
    page: int,
    *,
    columns: str = "ALL",
    filter_text: str | None = None,
    sort_column: str | None = None,
    sort_types: str = "-1",
    page_size: int = 500,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "reportName": report_name,
        "columns": columns,
        "pageNumber": page,
        "pageSize": page_size,
        "source": "WEB",
        "client": "WEB",
    }
    if filter_text:
        params["filter"] = filter_text
    if sort_column:
        params["sortColumns"] = sort_column
        params["sortTypes"] = sort_types
    response = await client.get(EASTMONEY_URL, params=params)
    response.raise_for_status()
    body = response.json()
    if not body.get("success"):
        result = body.get("result") or {}
        # 东方财富翻到最后一页后会返回“参数不能为空”，视作没有更多数据。
        if page > 1 and not result.get("data"):
            return result
        raise RuntimeError(body.get("message") or report_name)
    return body.get("result") or {}


def _margin_symbol(code: str, market_name: str) -> str:
    if "深" in market_name:
        suffix = "SZ"
    elif "北" in market_name:
        suffix = "BJ"
    else:
        suffix = "SH"
    return f"{code}.{suffix}"


async def fetch_margin_latest(
    client: httpx.AsyncClient,
) -> tuple[date | None, list[dict[str, Any]]]:
    latest: date | None = None
    rows: list[dict[str, Any]] = []

    for page in range(1, 21):
        result = await _get_page(
            client,
            "RPTA_WEB_RZRQ_GGMX",
            page,
            columns=(
                "DATE,MARKET,SCODE,SECNAME,RZYE,RQYE,RZRQYE,RZMRE,"
                "RZCHE,RZJME,RQYL,RQMCL,RQCHL,RQJMG,RZYEZB,SPJ,ZDF"
            ),
            sort_column="DATE,SCODE",
            sort_types="-1,-1",
        )
        data = result.get("data") or []
        if not data:
            break

        page_dates = [
            item_date
            for item in data
            if (item_date := _date(item.get("DATE"))) is not None
        ]
        if not page_dates:
            break
        if latest is None:
            latest = max(page_dates)

        rows.extend(
            item
            for item in data
            if _date(item.get("DATE")) == latest
        )
        if min(page_dates) < latest:
            break

    return latest, rows


async def sync_margin(db: AsyncSession) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        latest, data = await fetch_margin_latest(client)
    if latest is None or not data:
        return {"date": None, "rows": 0}

    payload = []
    for item in data:
        code = str(item.get("SCODE") or "").strip()
        if not code:
            continue
        market_name = str(item.get("MARKET") or "")
        payload.append(
            {
                "symbol": _margin_symbol(code, market_name),
                "trade_date": latest,
                "market_name": market_name,
                "name": str(item.get("SECNAME") or code),
                "financing_balance": _dec(item.get("RZYE")),
                "securities_balance": _dec(item.get("RQYE")),
                "total_balance": _dec(item.get("RZRQYE")),
                "financing_buy": _dec(item.get("RZMRE")),
                "financing_repay": _dec(item.get("RZCHE")),
                "financing_net_buy": _dec(item.get("RZJME")),
                "securities_balance_volume": _int(item.get("RQYL")),
                "securities_sell_volume": _int(item.get("RQMCL")),
                "securities_repay_volume": _int(item.get("RQCHL")),
                "securities_net_sell": _int(item.get("RQJMG")),
                "financing_balance_ratio": _dec(item.get("RZYEZB")),
                "close": _dec(item.get("SPJ")),
                "pct_chg": _dec(item.get("ZDF")),
                "source": "eastmoney",
            }
        )

    count = await upsert_rows(
        db,
        MarginDetail,
        _dedupe(payload, ("symbol", "trade_date")),
        ["symbol", "trade_date"],
    )
    return {"date": latest.isoformat(), "rows": count}


async def fetch_northbound_holdings_latest(
    client: httpx.AsyncClient,
) -> tuple[date | None, list[dict[str, Any]]]:
    first = await _get_page(
        client,
        "RPT_MUTUAL_HOLDSTOCKNORTH_STA",
        1,
        columns=(
            "SECUCODE,TRADE_DATE,SECURITY_NAME,HOLD_SHARES,"
            "HOLD_MARKET_CAP,HOLD_SHARES_RATIO,FREE_SHARES_RATIO"
        ),
        sort_column="TRADE_DATE,SECUCODE",
        sort_types="-1,-1",
    )
    first_rows = first.get("data") or []
    if not first_rows:
        return None, []
    latest = _date(first_rows[0].get("TRADE_DATE"))
    if latest is None:
        return None, []

    rows: list[dict[str, Any]] = []
    filter_text = f"(TRADE_DATE='{latest.isoformat()}')"
    for page in range(1, 31):
        result = await _get_page(
            client,
            "RPT_MUTUAL_HOLDSTOCKNORTH_STA",
            page,
            columns=(
                "SECUCODE,TRADE_DATE,SECURITY_NAME,HOLD_SHARES,"
                "HOLD_MARKET_CAP,HOLD_SHARES_RATIO,FREE_SHARES_RATIO"
            ),
            filter_text=filter_text,
            sort_column="SECUCODE",
            sort_types="1",
        )
        data = result.get("data") or []
        if not data:
            break
        rows.extend(data)
    return latest, rows


async def sync_northbound_holdings(
    db: AsyncSession,
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        latest, data = await fetch_northbound_holdings_latest(client)
    if latest is None or not data:
        return {"date": None, "rows": 0}

    payload = []
    for item in data:
        symbol = str(item.get("SECUCODE") or "").upper()
        if not symbol:
            continue
        payload.append(
            {
                "symbol": symbol,
                "trade_date": latest,
                "name": str(item.get("SECURITY_NAME") or symbol),
                "hold_shares": _int(item.get("HOLD_SHARES")),
                "hold_market_cap": _dec(item.get("HOLD_MARKET_CAP")),
                "hold_shares_ratio": _dec(item.get("HOLD_SHARES_RATIO")),
                "free_shares_ratio": _dec(item.get("FREE_SHARES_RATIO")),
                "source": "eastmoney",
            }
        )

    count = await upsert_rows(
        db,
        NorthboundHolding,
        _dedupe(payload, ("symbol", "trade_date")),
        ["symbol", "trade_date"],
    )
    return {"date": latest.isoformat(), "rows": count}


async def fetch_northbound_flows(
    client: httpx.AsyncClient,
    days: int = 60,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen_dates: set[date] = set()

    for page in range(1, 6):
        result = await _get_page(
            client,
            "RPT_MUTUAL_DEAL_HISTORY",
            page,
            columns=(
                "MUTUAL_TYPE,TRADE_DATE,NET_DEAL_AMT,BUY_AMT,SELL_AMT,"
                "DEAL_AMT,INDEX_CLOSE_PRICE,INDEX_CHANGE_RATE"
            ),
            sort_column="TRADE_DATE,MUTUAL_TYPE",
            sort_types="-1,1",
        )
        data = result.get("data") or []
        if not data:
            break
        rows.extend(data)
        for item in data:
            item_date = _date(item.get("TRADE_DATE"))
            if item_date is not None:
                seen_dates.add(item_date)
        if len(seen_dates) >= days:
            break

    ordered_dates = sorted(seen_dates, reverse=True)[:days]
    keep = set(ordered_dates)
    return [
        item
        for item in rows
        if _date(item.get("TRADE_DATE")) in keep
        and str(item.get("MUTUAL_TYPE")) in MUTUAL_TYPES
    ]


async def sync_northbound_flows(
    db: AsyncSession, days: int = 60
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        data = await fetch_northbound_flows(client, days=days)
    if not data:
        return {"dates": 0, "rows": 0}

    payload = []
    for item in data:
        mutual_type = str(item.get("MUTUAL_TYPE") or "")
        trade_date = _date(item.get("TRADE_DATE"))
        if trade_date is None:
            continue
        net_buy = _dec(item.get("NET_DEAL_AMT"))
        buy = _dec(item.get("BUY_AMT"))
        sell = _dec(item.get("SELL_AMT"))
        turnover = _dec(item.get("DEAL_AMT"))
        payload.append(
            {
                "trade_date": trade_date,
                "mutual_type": mutual_type,
                "name": MUTUAL_TYPES[mutual_type],
                "net_buy_amount": net_buy * AMOUNT_UNIT
                if net_buy is not None
                else None,
                "buy_amount": buy * AMOUNT_UNIT if buy is not None else None,
                "sell_amount": sell * AMOUNT_UNIT
                if sell is not None
                else None,
                "turnover_amount": turnover * AMOUNT_UNIT
                if turnover is not None
                else None,
                "index_close": _dec(item.get("INDEX_CLOSE_PRICE")),
                "index_change_rate": _dec(item.get("INDEX_CHANGE_RATE")),
                "source": "eastmoney",
            }
        )

    count = await upsert_rows(
        db,
        NorthboundFlow,
        _dedupe(payload, ("trade_date", "mutual_type")),
        ["trade_date", "mutual_type"],
    )
    dates = {item["trade_date"] for item in payload}
    return {"dates": len(dates), "rows": count}


async def sync_capital(db: AsyncSession) -> dict[str, Any]:
    margin = await sync_margin(db)
    holdings = await sync_northbound_holdings(db)
    flows = await sync_northbound_flows(db)

    latest = await db.scalar(select(func.max(StockDailySnapshot.trade_date)))
    snapshot_count = 0
    if latest is not None:
        snapshot_count = await build_snapshot_for_date(
            db, latest, snapshot_source="sina"
        )

    return {
        "margin": margin,
        "northbound_holdings": holdings,
        "northbound_flows": flows,
        "snapshot": snapshot_count,
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="同步融资融券与北向资金")
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--no-rebuild", action="store_true")
    args = parser.parse_args()

    await init_db()
    async with SessionLocal() as db:
        margin = await sync_margin(db)
        holdings = await sync_northbound_holdings(db)
        flows = await sync_northbound_flows(db, days=args.days)
        snapshot_count = 0
        if not args.no_rebuild:
            latest = await db.scalar(
                select(func.max(StockDailySnapshot.trade_date))
            )
            if latest is not None:
                snapshot_count = await build_snapshot_for_date(
                    db, latest, snapshot_source="sina"
                )
        print(
            {
                "margin": margin,
                "holdings": holdings,
                "flows": flows,
                "snapshot": snapshot_count,
            }
        )


if __name__ == "__main__":
    asyncio.run(main())
