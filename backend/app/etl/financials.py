"""财务数据同步：东方财富数据中心（原型用）。

接口返回某个报告期的全市场业绩数据，一次分页拉取，不需要 token。
正式生产仍建议使用 Tushare fina_indicator / Wind / iFinD。
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FinancialReport, StockDailySnapshot
from app.etl.snapshot import build_snapshot_for_date
from app.etl.upsert import upsert_rows

EASTMONEY_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://data.eastmoney.com/",
}


def _dec(value: Any) -> Decimal | None:
    if value is None or value == "" or value == "-":
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def _report_type(item: dict[str, Any], report_period: date) -> str:
    qdate = str(item.get("QDATE") or "")
    if qdate.endswith("Q1"):
        return "Q1"
    if qdate.endswith("Q2"):
        return "H1"
    if qdate.endswith("Q3"):
        return "Q3"
    if qdate.endswith("Q4"):
        return "FY"
    return {
        3: "Q1",
        6: "H1",
        9: "Q3",
        12: "FY",
    }.get(report_period.month, "FY")


def _default_report_date(today: date | None = None) -> str:
    today = today or date.today()
    if today.month >= 10:
        return f"{today.year}-09-30"
    if today.month >= 7:
        return f"{today.year}-06-30"
    if today.month >= 4:
        return f"{today.year}-03-31"
    return f"{today.year - 1}-12-31"


def _previous_period(period: date) -> date:
    if period.month == 3:
        return date(period.year - 1, 12, 31)
    if period.month == 6:
        return date(period.year, 3, 31)
    if period.month == 9:
        return date(period.year, 6, 30)
    return date(period.year, 9, 30)


async def sync_financials(
    db: AsyncSession,
    report_date: str,
    page_size: int = 500,
    rebuild_snapshot: bool = True,
) -> dict[str, int]:
    rows_by_key: dict[tuple, dict[str, Any]] = {}
    page = 1
    pages = 1

    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        while page <= pages:
            response = await client.get(
                EASTMONEY_URL,
                params={
                    "reportName": "RPT_LICO_FN_CPD",
                    "columns": "ALL",
                    "filter": f"(REPORTDATE='{report_date}')",
                    "pageNumber": page,
                    "pageSize": page_size,
                    "sortTypes": -1,
                    "sortColumns": "UPDATE_DATE",
                    "source": "WEB",
                    "client": "WEB",
                },
                headers=HEADERS,
            )
            response.raise_for_status()
            body = response.json()
            result = body.get("result") or {}
            pages = int(result.get("pages") or 1)
            data = result.get("data") or []
            if not data:
                break

            for item in data:
                secucode = str(item.get("SECUCODE") or "").upper()
                if not secucode.endswith((".SH", ".SZ")):
                    continue
                report_period = _parse_date(item.get("REPORTDATE"))
                announce_date = _parse_date(item.get("NOTICE_DATE"))
                if report_period is None or announce_date is None:
                    continue

                report_type = _report_type(item, report_period)
                key = (secucode, report_period, report_type, 1)
                rows_by_key[key] = {
                    "symbol": secucode,
                    "report_period": report_period,
                    "report_type": report_type,
                    "revision_no": 1,
                    "announce_date": announce_date,
                    "revenue": _dec(item.get("TOTAL_OPERATE_INCOME")),
                    "net_profit": _dec(item.get("PARENT_NETPROFIT")),
                    "roe": _dec(item.get("WEIGHTAVG_ROE")),
                    "revenue_yoy": _dec(item.get("YSTZ")),
                    "net_profit_yoy": _dec(item.get("SJLTZ")),
                    "source": "eastmoney",
                }

            print(
                f"  财报第 {page}/{pages} 页，累计 {len(rows_by_key)} 条"
            )
            page += 1
            await asyncio.sleep(0.2)

    rows = list(rows_by_key.values())
    count = await upsert_rows(
        db,
        FinancialReport,
        rows,
        ["symbol", "report_period", "report_type", "revision_no"],
    )

    latest = await db.scalar(select(func.max(StockDailySnapshot.trade_date)))
    snapshot_count = 0
    if rebuild_snapshot and latest is not None:
        snapshot_count = await build_snapshot_for_date(
            db, latest, snapshot_source="eastmoney"
        )

    return {"financials": count, "snapshot": snapshot_count}


async def sync_financial_history(
    db: AsyncSession,
    periods: int = 8,
    rebuild_snapshot: bool = True,
) -> dict[str, int]:
    period = datetime.strptime(
        _default_report_date(), "%Y-%m-%d"
    ).date()
    total = 0
    for index in range(max(1, periods)):
        value = period.isoformat()
        result = await sync_financials(
            db, value, rebuild_snapshot=False
        )
        total += result["financials"]
        print(f"财务 {index + 1}/{periods}: {value} -> {result['financials']}")
        period = _previous_period(period)

    snapshot_count = 0
    if rebuild_snapshot:
        latest = await db.scalar(select(func.max(StockDailySnapshot.trade_date)))
        if latest is not None:
            snapshot_count = await build_snapshot_for_date(
                db, latest, snapshot_source="eastmoney"
            )
    return {"financials": total, "snapshot": snapshot_count}


async def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="同步财务数据")
    parser.add_argument("--report-date", default=None)
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--periods", type=int, default=8)
    parser.add_argument("--no-rebuild", action="store_true")
    args = parser.parse_args()

    from app.db.session import SessionLocal, init_db

    await init_db()
    async with SessionLocal() as db:
        if args.history:
            result = await sync_financial_history(
                db,
                periods=args.periods,
                rebuild_snapshot=not args.no_rebuild,
            )
        else:
            result = await sync_financials(
                db,
                args.report_date or _default_report_date(),
                rebuild_snapshot=not args.no_rebuild,
            )
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
