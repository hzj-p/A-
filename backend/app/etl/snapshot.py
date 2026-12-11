from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    DailyBasic,
    DailyQuote,
    FinancialReport,
    Security,
    StockDailySnapshot,
)
from app.etl.upsert import upsert_rows


def _decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _pct_change(current: Decimal | None, base: Decimal | None) -> Decimal | None:
    if current is None or base is None or base == 0:
        return None
    return ((current / base) - Decimal(1)) * Decimal(100)


async def build_snapshot_for_date(
    db: AsyncSession,
    trade_date: date,
    snapshot_source: str = "tushare",
) -> int:
    """按交易日构建选股快照。

    P0 为正确性优先：一次性取出近 45 天行情，在内存中按证券计算 5/20 日收益。
    数据量扩大后可改成 SQL 窗口函数或增量计算。
    """

    securities = (await db.scalars(select(Security))).all()
    quotes = (
        await db.scalars(
            select(DailyQuote).where(DailyQuote.trade_date == trade_date)
        )
    ).all()
    basics = (
        await db.scalars(
            select(DailyBasic).where(DailyBasic.trade_date == trade_date)
        )
    ).all()

    window_start = trade_date - timedelta(days=60)
    history = (
        await db.scalars(
            select(DailyQuote).where(
                DailyQuote.trade_date >= window_start,
                DailyQuote.trade_date <= trade_date,
            )
        )
    ).all()

    history_by_symbol: dict[str, list[DailyQuote]] = defaultdict(list)
    for item in history:
        history_by_symbol[item.symbol].append(item)

    reports = (
        await db.scalars(
            select(FinancialReport).where(
                FinancialReport.announce_date <= trade_date
            )
        )
    ).all()
    latest_report_by_symbol: dict[str, FinancialReport] = {}
    for report in sorted(
        reports,
        key=lambda item: (
            item.report_period,
            item.announce_date or date.min,
            item.revision_no,
        ),
    ):
        latest_report_by_symbol[report.symbol] = report

    quote_by_symbol = {item.symbol: item for item in quotes}
    basic_by_symbol = {item.symbol: item for item in basics}
    snapshot_id = str(uuid.uuid4())
    rows: list[dict[str, Any]] = []

    for security in securities:
        quote = quote_by_symbol.get(security.symbol)
        if quote is None:
            continue

        series = sorted(
            history_by_symbol.get(security.symbol, []),
            key=lambda item: item.trade_date,
        )
        adjusted_closes: list[Decimal] = []
        for item in series:
            if item.close is None:
                continue
            factor = item.adj_factor or Decimal(1)
            adjusted_closes.append(item.close * factor)

        ret_5d = (
            _pct_change(adjusted_closes[-1], adjusted_closes[-6])
            if len(adjusted_closes) >= 6
            else None
        )
        ret_20d = (
            _pct_change(adjusted_closes[-1], adjusted_closes[-21])
            if len(adjusted_closes) >= 21
            else None
        )

        basic = basic_by_symbol.get(security.symbol)
        report = latest_report_by_symbol.get(security.symbol)
        missing_fields: list[str] = []
        for field_name, value in {
            "close": quote.close,
            "pct_chg": quote.pct_chg,
            "amount": quote.amount,
            "total_mv": basic.total_mv if basic else None,
            "turnover_rate": basic.turnover_rate if basic else None,
            "pe_ttm": basic.pe_ttm if basic else None,
            "pb": basic.pb if basic else None,
            "roe": report.roe if report else None,
            "revenue_yoy": report.revenue_yoy if report else None,
            "net_profit_yoy": report.net_profit_yoy if report else None,
        }.items():
            if value is None:
                missing_fields.append(field_name)

        rows.append(
            {
                "trade_date": trade_date,
                "symbol": security.symbol,
                "snapshot_id": snapshot_id,
                "market": security.market,
                "board": security.board,
                "name": security.name,
                "trade_status": "trading",
                "is_st": security.is_st,
                "price_date": quote.trade_date,
                "close": quote.close,
                "pct_chg": quote.pct_chg,
                "ret_5d": ret_5d,
                "ret_20d": ret_20d,
                "amount": quote.amount,
                "total_mv": basic.total_mv if basic else None,
                "circ_mv": basic.circ_mv if basic else None,
                "turnover_rate": basic.turnover_rate if basic else None,
                "pe_ttm": basic.pe_ttm if basic else None,
                "pb": basic.pb if basic else None,
                "roe": report.roe if report else None,
                "revenue_yoy": report.revenue_yoy if report else None,
                "net_profit_yoy": report.net_profit_yoy if report else None,
                "missing_fields": missing_fields,
                "source": snapshot_source,
            }
        )

    return await upsert_rows(
        db,
        StockDailySnapshot,
        rows,
        ["trade_date", "symbol"],
    )
