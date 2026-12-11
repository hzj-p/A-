"""公司行动数据：分红送转、限售解禁、股权质押（东方财富数据中心，原型用）。

- 分红送转：保留最近两年的方案，含每 10 股派息、送转比例和股息率；
- 限售解禁：保留未来 N 个自然日的解禁批次；
- 股权质押：最新披露日全市场个股质押比例、质押市值和质押笔数。
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
from datetime import date, timedelta
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    DividendPlan,
    PledgeSnapshot,
    Security,
    StockDailySnapshot,
    UnlockEvent,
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


async def sync_dividends(
    db: AsyncSession,
    symbols: set[str] | None = None,
    cutoff: date | None = None,
) -> dict[str, Any]:
    symbols = symbols or await _local_symbols(db)
    cutoff = cutoff or date(date.today().year - 2, 1, 1)
    rows: list[dict[str, Any]] = []

    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        for page in range(1, 41):
            result = await _get_page(
                client,
                "RPT_SHAREBONUS_DET",
                page,
                columns=(
                    "SECUCODE,SECURITY_NAME_ABBR,REPORT_DATE,"
                    "PLAN_NOTICE_DATE,EQUITY_RECORD_DATE,EX_DIVIDEND_DATE,"
                    "PRETAX_BONUS_RMB,BONUS_RATIO,IT_RATIO,DIVIDENT_RATIO,"
                    "ASSIGN_PROGRESS,IMPL_PLAN_PROFILE"
                ),
                sort_column="PLAN_NOTICE_DATE,SECUCODE,REPORT_DATE",
                sort_types="-1,-1,-1",
            )
            data = result.get("data") or []
            if not data:
                break
            page_dates = [
                item_date
                for item in data
                if (item_date := _date(item.get("PLAN_NOTICE_DATE")))
                is not None
            ]
            if not page_dates:
                break
            rows.extend(
                item
                for item in data
                if (_date(item.get("PLAN_NOTICE_DATE")) or cutoff) >= cutoff
            )
            if min(page_dates) < cutoff:
                break

    payload = []
    for item in rows:
        symbol = str(item.get("SECUCODE") or "").upper()
        report_period = _date(item.get("REPORT_DATE"))
        notice_date = _date(item.get("PLAN_NOTICE_DATE"))
        if symbol not in symbols or report_period is None or notice_date is None:
            continue
        dividend_yield = _dec(item.get("DIVIDENT_RATIO"))
        payload.append(
            {
                "symbol": symbol,
                "report_period": report_period,
                "plan_notice_date": notice_date,
                "name": str(item.get("SECURITY_NAME_ABBR") or symbol),
                "equity_record_date": _date(item.get("EQUITY_RECORD_DATE")),
                "ex_dividend_date": _date(item.get("EX_DIVIDEND_DATE")),
                "pretax_bonus_per10": _dec(item.get("PRETAX_BONUS_RMB")),
                "bonus_ratio": _dec(item.get("BONUS_RATIO")),
                "transfer_ratio": _dec(item.get("IT_RATIO")),
                "dividend_yield": dividend_yield * 100
                if dividend_yield is not None
                else None,
                "progress": item.get("ASSIGN_PROGRESS"),
                "plan_profile": item.get("IMPL_PLAN_PROFILE"),
                "source": "eastmoney",
            }
        )

    count = await upsert_rows(
        db,
        DividendPlan,
        _dedupe(payload, ("symbol", "report_period", "plan_notice_date")),
        ["symbol", "report_period", "plan_notice_date"],
    )
    return {"cutoff": cutoff.isoformat(), "rows": count}


async def sync_unlocks(
    db: AsyncSession,
    symbols: set[str] | None = None,
    days: int = 365,
) -> dict[str, Any]:
    symbols = symbols or await _local_symbols(db)
    today = date.today()
    end = today + timedelta(days=days)
    filter_text = (
        f"(FREE_DATE>='{today.isoformat()}')"
        f"(FREE_DATE<='{end.isoformat()}')"
    )
    payload = []

    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        for page in range(1, 31):
            result = await _get_page(
                client,
                "RPT_LIFT_STAGE",
                page,
                columns=(
                    "SECUCODE,SECURITY_NAME_ABBR,FREE_DATE,BATCH_HOLDER_NUM,"
                    "CURRENT_FREE_SHARES,LIFT_MARKET_CAP,FREE_RATIO,"
                    "TOTALSHARES_RATIO,FREE_SHARES_TYPE"
                ),
                filter_text=filter_text,
                sort_column="FREE_DATE,SECUCODE",
                sort_types="1,1",
            )
            data = result.get("data") or []
            if not data:
                break
            for item in data:
                symbol = str(item.get("SECUCODE") or "").upper()
                free_date = _date(item.get("FREE_DATE"))
                if symbol not in symbols or free_date is None:
                    continue
                free_shares = _dec(item.get("CURRENT_FREE_SHARES"))
                lift_cap = _dec(item.get("LIFT_MARKET_CAP"))
                free_ratio = _dec(item.get("FREE_RATIO"))
                total_ratio = _dec(item.get("TOTALSHARES_RATIO"))
                raw_key = "|".join(
                    [
                        symbol,
                        free_date.isoformat(),
                        str(item.get("FREE_SHARES_TYPE") or ""),
                        str(item.get("CURRENT_FREE_SHARES") or ""),
                        str(item.get("BATCH_HOLDER_NUM") or ""),
                    ]
                )
                payload.append(
                    {
                        "event_key": hashlib.sha256(
                            raw_key.encode()
                        ).hexdigest()[:40],
                        "symbol": symbol,
                        "free_date": free_date,
                        "name": str(
                            item.get("SECURITY_NAME_ABBR") or symbol
                        ),
                        "batch_holder_num": _int(
                            item.get("BATCH_HOLDER_NUM")
                        ),
                        "free_shares": int(free_shares * 10000)
                        if free_shares is not None
                        else None,
                        "lift_market_cap": lift_cap * 10000
                        if lift_cap is not None
                        else None,
                        "free_ratio": free_ratio * 100
                        if free_ratio is not None
                        else None,
                        "total_shares_ratio": total_ratio * 100
                        if total_ratio is not None
                        else None,
                        "free_shares_type": item.get("FREE_SHARES_TYPE"),
                        "source": "eastmoney",
                    }
                )

    count = await upsert_rows(
        db,
        UnlockEvent,
        _dedupe(payload, ("event_key",)),
        ["event_key"],
    )
    return {"start": today.isoformat(), "end": end.isoformat(), "rows": count}


async def sync_pledges(
    db: AsyncSession,
    symbols: set[str] | None = None,
) -> dict[str, Any]:
    symbols = symbols or await _local_symbols(db)
    latest: date | None = None
    data: list[dict[str, Any]] = []

    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        client.headers.update(HEADERS)
        for page in range(1, 11):
            result = await _get_page(
                client,
                "RPT_CSDC_LIST",
                page,
                columns=(
                    "SECUCODE,SECURITY_NAME_ABBR,TRADE_DATE,PLEDGE_RATIO,"
                    "PLEDGE_MARKET_CAP,REPURCHASE_BALANCE,PLEDGE_DEAL_NUM,"
                    "INDUSTRY"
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
        market_cap = _dec(item.get("PLEDGE_MARKET_CAP"))
        balance = _dec(item.get("REPURCHASE_BALANCE"))
        payload.append(
            {
                "symbol": symbol,
                "trade_date": latest,
                "name": str(item.get("SECURITY_NAME_ABBR") or symbol),
                "pledge_ratio": _dec(item.get("PLEDGE_RATIO")),
                "pledge_market_cap": market_cap * 10000
                if market_cap is not None
                else None,
                "repurchase_balance": balance * 10000
                if balance is not None
                else None,
                "pledge_deal_num": _int(item.get("PLEDGE_DEAL_NUM")),
                "industry": item.get("INDUSTRY"),
                "source": "eastmoney",
            }
        )

    count = await upsert_rows(
        db,
        PledgeSnapshot,
        _dedupe(payload, ("symbol", "trade_date")),
        ["symbol", "trade_date"],
    )
    return {"date": latest.isoformat(), "rows": count}


async def sync_corporate(db: AsyncSession) -> dict[str, Any]:
    symbols = await _local_symbols(db)
    dividends = await sync_dividends(db, symbols)
    unlocks = await sync_unlocks(db, symbols)
    pledges = await sync_pledges(db, symbols)

    latest = await db.scalar(select(func.max(StockDailySnapshot.trade_date)))
    snapshot_count = 0
    if latest is not None:
        snapshot_count = await build_snapshot_for_date(
            db, latest, snapshot_source="sina"
        )

    return {
        "dividends": dividends,
        "unlocks": unlocks,
        "pledges": pledges,
        "snapshot": snapshot_count,
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="同步分红、解禁和股权质押")
    parser.add_argument("--dividend-years", type=int, default=2)
    parser.add_argument("--unlock-days", type=int, default=365)
    parser.add_argument("--no-rebuild", action="store_true")
    args = parser.parse_args()

    await init_db()
    async with SessionLocal() as db:
        symbols = await _local_symbols(db)
        cutoff = date(date.today().year - args.dividend_years, 1, 1)
        dividends = await sync_dividends(db, symbols, cutoff=cutoff)
        unlocks = await sync_unlocks(
            db, symbols, days=args.unlock_days
        )
        pledges = await sync_pledges(db, symbols)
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
                "dividends": dividends,
                "unlocks": unlocks,
                "pledges": pledges,
                "snapshot": snapshot_count,
            }
        )


if __name__ == "__main__":
    asyncio.run(main())
