"""事件数据：龙虎榜、大宗交易、股东户数（东方财富数据中心，原型用）。

- 龙虎榜：保留最新披露日的个股买卖汇总与上榜原因；
- 大宗交易：保留最近 N 个交易日的逐笔成交；
- 股东户数：保留每只股票最近一次披露。
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
from datetime import date
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    BlockTrade,
    DragonTigerDetail,
    DragonTigerSeat,
    Security,
    ShareholderCount,
    StockDailySnapshot,
)
from app.db.session import SessionLocal, init_db
from app.etl.capital import (
    HEADERS,
    _date,
    _dec,
    _dedupe,
    _get_page,
    _int,
)
from app.etl.snapshot import build_snapshot_for_date
from app.etl.upsert import upsert_rows


async def _local_symbols(db: AsyncSession) -> set[str]:
    return set((await db.scalars(select(Security.symbol))).all())


async def sync_dragon_tiger(
    db: AsyncSession, symbols: set[str] | None = None
) -> dict[str, Any]:
    symbols = symbols or await _local_symbols(db)
    latest: date | None = None
    data: list[dict[str, Any]] = []

    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        for page in range(1, 11):
            result = await _get_page(
                client,
                "RPT_DAILYBILLBOARD_DETAILSNEW",
                page,
                columns=(
                    "TRADE_DATE,SECUCODE,SECURITY_NAME_ABBR,CLOSE_PRICE,"
                    "CHANGE_RATE,TURNOVERRATE,BILLBOARD_BUY_AMT,"
                    "BILLBOARD_SELL_AMT,BILLBOARD_NET_AMT,BILLBOARD_DEAL_AMT,"
                    "DEAL_AMOUNT_RATIO,EXPLANATION,MARKET"
                ),
                sort_column="TRADE_DATE,SECUCODE",
                sort_types="-1,-1",
            )
            rows = result.get("data") or []
            if not rows:
                break
            page_dates = [
                item_date
                for item in rows
                if (item_date := _date(item.get("TRADE_DATE"))) is not None
            ]
            if not page_dates:
                break
            if latest is None:
                latest = max(page_dates)
            data.extend(
                item for item in rows if _date(item.get("TRADE_DATE")) == latest
            )
            if min(page_dates) < latest:
                break

    if latest is None or not data:
        return {"date": None, "rows": 0}

    payload = []
    for item in data:
        symbol = str(item.get("SECUCODE") or "").upper()
        if symbol not in symbols:
            continue
        payload.append(
            {
                "symbol": symbol,
                "trade_date": latest,
                "name": str(item.get("SECURITY_NAME_ABBR") or symbol),
                "close": _dec(item.get("CLOSE_PRICE")),
                "pct_chg": _dec(item.get("CHANGE_RATE")),
                "turnover_rate": _dec(item.get("TURNOVERRATE")),
                "buy_amount": _dec(item.get("BILLBOARD_BUY_AMT")),
                "sell_amount": _dec(item.get("BILLBOARD_SELL_AMT")),
                "net_amount": _dec(item.get("BILLBOARD_NET_AMT")),
                "deal_amount": _dec(item.get("BILLBOARD_DEAL_AMT")),
                "deal_amount_ratio": _dec(item.get("DEAL_AMOUNT_RATIO")),
                "explanation": item.get("EXPLANATION"),
                "market": item.get("MARKET"),
                "source": "eastmoney",
            }
        )

    count = await upsert_rows(
        db,
        DragonTigerDetail,
        _dedupe(payload, ("symbol", "trade_date")),
        ["symbol", "trade_date"],
    )
    return {"date": latest.isoformat(), "rows": count}


async def sync_dragon_tiger_seats(
    db: AsyncSession,
    trade_date: date,
    symbols: set[str] | None = None,
) -> dict[str, Any]:
    symbols = symbols or await _local_symbols(db)
    filter_text = f"(TRADE_DATE='{trade_date.isoformat()}')"
    rows: list[dict[str, Any]] = []

    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        for side, report, sort_column in (
            ("buy", "RPT_BILLBOARD_DAILYDETAILSBUY", "BUY"),
            ("sell", "RPT_BILLBOARD_DAILYDETAILSSELL", "SELL"),
        ):
            for page in range(1, 6):
                result = await _get_page(
                    client,
                    report,
                    page,
                    columns=(
                        "SECUCODE,TRADE_DATE,OPERATEDEPT_NAME,BUY,SELL,"
                        "NET,EXPLANATION"
                    ),
                    filter_text=filter_text,
                    sort_column=sort_column,
                )
                data = result.get("data") or []
                if not data:
                    break
                for item in data:
                    symbol = str(item.get("SECUCODE") or "").upper()
                    if symbol not in symbols:
                        continue
                    rows.append({**item, "_side": side})
                if len(data) < 500:
                    break

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for item in rows:
        symbol = str(item.get("SECUCODE") or "").upper()
        grouped.setdefault((symbol, item["_side"]), []).append(item)

    payload = []
    for (symbol, side), items in grouped.items():
        sort_key = "BUY" if side == "buy" else "SELL"
        items.sort(
            key=lambda item: float(item.get(sort_key) or 0), reverse=True
        )
        for rank, item in enumerate(items[:5], start=1):
            department = str(item.get("OPERATEDEPT_NAME") or "")
            raw_key = f"{symbol}|{trade_date}|{side}|{department}"
            payload.append(
                {
                    "seat_key": hashlib.sha256(
                        raw_key.encode()
                    ).hexdigest()[:40],
                    "symbol": symbol,
                    "trade_date": trade_date,
                    "side": side,
                    "rank": rank,
                    "department": department,
                    "buy_amount": _dec(item.get("BUY")),
                    "sell_amount": _dec(item.get("SELL")),
                    "net_amount": _dec(item.get("NET")),
                    "explanation": item.get("EXPLANATION"),
                    "source": "eastmoney",
                }
            )

    count = await upsert_rows(
        db,
        DragonTigerSeat,
        _dedupe(payload, ("seat_key",)),
        ["seat_key"],
    )
    return {"date": trade_date.isoformat(), "rows": count}


def _block_trade_key(item: dict[str, Any]) -> str:
    raw = "|".join(
        str(item.get(key) or "")
        for key in (
            "SECUCODE",
            "TRADE_DATE",
            "DEAL_PRICE",
            "DEAL_VOLUME",
            "DEAL_AMT",
            "BUYER_NAME",
            "SELLER_NAME",
        )
    )
    return hashlib.sha256(raw.encode()).hexdigest()[:40]


async def sync_block_trades(
    db: AsyncSession,
    days: int = 60,
    symbols: set[str] | None = None,
) -> dict[str, Any]:
    symbols = symbols or await _local_symbols(db)
    rows: list[dict[str, Any]] = []
    seen_dates: set[date] = set()

    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        for page in range(1, 31):
            result = await _get_page(
                client,
                "RPT_DATA_BLOCKTRADE",
                page,
                columns=(
                    "SECUCODE,SECURITY_NAME_ABBR,TRADE_DATE,DEAL_PRICE,"
                    "PREMIUM_RATIO,DEAL_VOLUME,DEAL_AMT,CLOSE_PRICE,"
                    "CHANGE_RATE,BUYER_NAME,SELLER_NAME"
                ),
                sort_column="TRADE_DATE,SECUCODE,DEAL_PRICE,DEAL_VOLUME",
                sort_types="-1,-1,-1,-1",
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
    payload = []
    for item in rows:
        symbol = str(item.get("SECUCODE") or "").upper()
        trade_date = _date(item.get("TRADE_DATE"))
        if symbol not in symbols or trade_date not in keep:
            continue
        payload.append(
            {
                "trade_key": _block_trade_key(item),
                "symbol": symbol,
                "trade_date": trade_date,
                "name": str(item.get("SECURITY_NAME_ABBR") or symbol),
                "deal_price": _dec(item.get("DEAL_PRICE")),
                "premium_ratio": _dec(item.get("PREMIUM_RATIO")),
                "deal_volume": _int(item.get("DEAL_VOLUME")),
                "deal_amount": _dec(item.get("DEAL_AMT")),
                "close": _dec(item.get("CLOSE_PRICE")),
                "pct_chg": _dec(item.get("CHANGE_RATE")),
                "buyer_name": item.get("BUYER_NAME"),
                "seller_name": item.get("SELLER_NAME"),
                "source": "eastmoney",
            }
        )

    count = await upsert_rows(
        db,
        BlockTrade,
        _dedupe(payload, ("trade_key",)),
        ["trade_key"],
    )
    return {
        "dates": len(ordered_dates),
        "rows": count,
    }


async def sync_shareholders(
    db: AsyncSession, symbols: set[str] | None = None
) -> dict[str, Any]:
    symbols = symbols or await _local_symbols(db)
    payload = []

    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        for page in range(1, 21):
            result = await _get_page(
                client,
                "RPT_HOLDERNUMLATEST",
                page,
                columns=(
                    "SECUCODE,SECURITY_NAME_ABBR,END_DATE,HOLDER_NUM,"
                    "PRE_HOLDER_NUM,HOLDER_NUM_CHANGE,HOLDER_NUM_RATIO,"
                    "AVG_MARKET_CAP,AVG_HOLD_NUM,HOLD_NOTICE_DATE"
                ),
                sort_column="END_DATE,SECUCODE",
                sort_types="-1,-1",
            )
            data = result.get("data") or []
            if not data:
                break
            for item in data:
                symbol = str(item.get("SECUCODE") or "").upper()
                end_date = _date(item.get("END_DATE"))
                if symbol not in symbols or end_date is None:
                    continue
                payload.append(
                    {
                        "symbol": symbol,
                        "end_date": end_date,
                        "name": str(
                            item.get("SECURITY_NAME_ABBR") or symbol
                        ),
                        "holder_num": _int(item.get("HOLDER_NUM")),
                        "prev_holder_num": _int(item.get("PRE_HOLDER_NUM")),
                        "holder_num_change": _int(
                            item.get("HOLDER_NUM_CHANGE")
                        ),
                        "holder_num_ratio": _dec(item.get("HOLDER_NUM_RATIO")),
                        "avg_market_cap": _dec(item.get("AVG_MARKET_CAP")),
                        "avg_hold_num": _dec(item.get("AVG_HOLD_NUM")),
                        "notice_date": _date(item.get("HOLD_NOTICE_DATE")),
                        "source": "eastmoney",
                    }
                )

    count = await upsert_rows(
        db,
        ShareholderCount,
        _dedupe(payload, ("symbol",)),
        ["symbol"],
    )
    return {"rows": count}


async def sync_events(db: AsyncSession, block_days: int = 60) -> dict[str, Any]:
    symbols = await _local_symbols(db)
    dragon = await sync_dragon_tiger(db, symbols)
    seats = {"rows": 0}
    if dragon["date"]:
        seats = await sync_dragon_tiger_seats(
            db, date.fromisoformat(dragon["date"]), symbols
        )
    blocks = await sync_block_trades(
        db, days=block_days, symbols=symbols
    )
    shareholders = await sync_shareholders(db, symbols)

    latest = await db.scalar(select(func.max(StockDailySnapshot.trade_date)))
    snapshot_count = 0
    if latest is not None:
        snapshot_count = await build_snapshot_for_date(
            db, latest, snapshot_source="sina"
        )

    return {
        "dragon_tiger": dragon,
        "dragon_tiger_seats": seats,
        "block_trades": blocks,
        "shareholders": shareholders,
        "snapshot": snapshot_count,
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="同步龙虎榜、大宗交易和股东户数")
    parser.add_argument("--block-days", type=int, default=60)
    parser.add_argument("--no-rebuild", action="store_true")
    args = parser.parse_args()

    await init_db()
    async with SessionLocal() as db:
        symbols = await _local_symbols(db)
        dragon = await sync_dragon_tiger(db, symbols)
        seats = {"rows": 0}
        if dragon["date"]:
            seats = await sync_dragon_tiger_seats(
                db, date.fromisoformat(dragon["date"]), symbols
            )
        blocks = await sync_block_trades(
            db, days=args.block_days, symbols=symbols
        )
        shareholders = await sync_shareholders(db, symbols)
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
                "dragon_tiger": dragon,
                "dragon_tiger_seats": seats,
                "block_trades": blocks,
                "shareholders": shareholders,
                "snapshot": snapshot_count,
            }
        )


if __name__ == "__main__":
    asyncio.run(main())
