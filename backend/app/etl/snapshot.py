from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import bindparam, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    DailyBasic,
    DailyQuote,
    DividendPlan,
    FinancialReport,
    IntradaySnapshot,
    MarginDetail,
    NorthboundHolding,
    PledgeSnapshot,
    Security,
    ShareholderCount,
    StockDailySnapshot,
    UnlockEvent,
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

    window_start = trade_date - timedelta(days=200)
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

    margin_date = await db.scalar(
        select(func.max(MarginDetail.trade_date)).where(
            MarginDetail.trade_date <= trade_date
        )
    )
    margin_by_symbol: dict[str, MarginDetail] = {}
    if margin_date is not None:
        margin_rows = (
            await db.scalars(
                select(MarginDetail).where(
                    MarginDetail.trade_date == margin_date
                )
            )
        ).all()
        margin_by_symbol = {row.symbol: row for row in margin_rows}

    northbound_date = await db.scalar(
        select(func.max(NorthboundHolding.trade_date)).where(
            NorthboundHolding.trade_date <= trade_date
        )
    )
    northbound_by_symbol: dict[str, NorthboundHolding] = {}
    if northbound_date is not None:
        northbound_rows = (
            await db.scalars(
                select(NorthboundHolding).where(
                    NorthboundHolding.trade_date == northbound_date
                )
            )
        ).all()
        northbound_by_symbol = {row.symbol: row for row in northbound_rows}

    shareholder_by_symbol: dict[str, ShareholderCount] = {}
    shareholder_rows = (
        await db.scalars(
            select(ShareholderCount).where(
                ShareholderCount.end_date <= trade_date
            )
        )
    ).all()
    shareholder_by_symbol = {row.symbol: row for row in shareholder_rows}

    dividend_by_symbol: dict[str, DividendPlan] = {}
    dividend_rows = (
        await db.scalars(
            select(DividendPlan)
            .where(DividendPlan.plan_notice_date <= trade_date)
            .order_by(
                DividendPlan.plan_notice_date.asc(),
                DividendPlan.report_period.asc(),
            )
        )
    ).all()
    for row in dividend_rows:
        dividend_by_symbol[row.symbol] = row

    pledge_date = await db.scalar(
        select(func.max(PledgeSnapshot.trade_date)).where(
            PledgeSnapshot.trade_date <= trade_date
        )
    )
    pledge_by_symbol: dict[str, PledgeSnapshot] = {}
    if pledge_date is not None:
        pledge_rows = (
            await db.scalars(
                select(PledgeSnapshot).where(
                    PledgeSnapshot.trade_date == pledge_date
                )
            )
        ).all()
        pledge_by_symbol = {row.symbol: row for row in pledge_rows}

    unlock_by_symbol: dict[str, UnlockEvent] = {}
    unlock_rows = (
        await db.scalars(
            select(UnlockEvent)
            .where(UnlockEvent.free_date >= trade_date)
            .order_by(UnlockEvent.free_date.asc())
        )
    ).all()
    for row in unlock_rows:
        unlock_by_symbol.setdefault(row.symbol, row)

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
        ret_60d = (
            _pct_change(adjusted_closes[-1], adjusted_closes[-61])
            if len(adjusted_closes) >= 61
            else None
        )

        recent = series[-120:]
        adjusted_highs = [
            (item.high or item.close) * (item.adj_factor or Decimal(1))
            for item in recent
            if item.high is not None or item.close is not None
        ]
        adjusted_lows = [
            (item.low or item.close) * (item.adj_factor or Decimal(1))
            for item in recent
            if item.low is not None or item.close is not None
        ]
        high_120d = max(adjusted_highs) if adjusted_highs else None
        low_120d = min(adjusted_lows) if adjusted_lows else None

        amplitude = None
        if (
            quote.high is not None
            and quote.low is not None
            and quote.pre_close not in (None, 0)
        ):
            amplitude = (
                (quote.high - quote.low) / quote.pre_close * Decimal(100)
            )

        prior = series[:-1]
        prior_volumes = [
            item.volume for item in prior[-5:] if item.volume is not None
        ]
        volume_ratio = None
        if quote.volume is not None and prior_volumes:
            average_volume = Decimal(sum(prior_volumes)) / Decimal(
                len(prior_volumes)
            )
            if average_volume != 0:
                volume_ratio = Decimal(quote.volume) / average_volume

        prior_amounts = [
            item.amount for item in prior[-20:] if item.amount is not None
        ]
        avg_amount_20d = (
            sum(prior_amounts) / Decimal(len(prior_amounts))
            if prior_amounts
            else None
        )

        basic = basic_by_symbol.get(security.symbol)
        report = latest_report_by_symbol.get(security.symbol)
        margin = margin_by_symbol.get(security.symbol)
        northbound = northbound_by_symbol.get(security.symbol)
        shareholder = shareholder_by_symbol.get(security.symbol)
        dividend = dividend_by_symbol.get(security.symbol)
        pledge = pledge_by_symbol.get(security.symbol)
        unlock = unlock_by_symbol.get(security.symbol)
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
                "industry": security.industry,
                "name": security.name,
                "trade_status": "trading",
                "is_st": security.is_st,
                "price_date": quote.trade_date,
                "close": quote.close,
                "pct_chg": quote.pct_chg,
                "ret_5d": ret_5d,
                "ret_20d": ret_20d,
                "ret_60d": ret_60d,
                "amplitude": amplitude,
                "volume_ratio": volume_ratio,
                "high_120d": high_120d,
                "low_120d": low_120d,
                "avg_amount_20d": avg_amount_20d,
                "margin_balance": margin.financing_balance if margin else None,
                "margin_net_buy": margin.financing_net_buy if margin else None,
                "margin_date": margin.trade_date if margin else None,
                "northbound_hold_market_cap": northbound.hold_market_cap
                if northbound
                else None,
                "northbound_hold_ratio": northbound.hold_shares_ratio
                if northbound
                else None,
                "northbound_date": northbound.trade_date if northbound else None,
                "holder_num": shareholder.holder_num
                if shareholder
                else None,
                "holder_num_change_ratio": shareholder.holder_num_ratio
                if shareholder
                else None,
                "holder_num_date": shareholder.end_date
                if shareholder
                else None,
                "dividend_yield": dividend.dividend_yield
                if dividend
                else None,
                "pledge_ratio": pledge.pledge_ratio if pledge else None,
                "next_unlock_date": unlock.free_date if unlock else None,
                "next_unlock_ratio": unlock.total_shares_ratio
                if unlock
                else None,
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


async def carry_forward_daily_basic(
    db: AsyncSession, trade_date: date
) -> int:
    """把上一交易日的估值字段带到当天，供盘中快照使用。

    批量报价接口不返回 PE/PB/市值/换手率；盘中先用上一日值占位，
    收盘完整同步时会用当日真实估值覆盖。
    """

    previous = await db.scalar(
        select(DailyBasic.trade_date)
        .where(DailyBasic.trade_date < trade_date)
        .order_by(DailyBasic.trade_date.desc())
        .limit(1)
    )
    if previous is None:
        return 0

    rows = (
        await db.scalars(
            select(DailyBasic).where(DailyBasic.trade_date == previous)
        )
    ).all()
    payload = [
        {
            "symbol": item.symbol,
            "trade_date": trade_date,
            "total_mv": item.total_mv,
            "circ_mv": item.circ_mv,
            "turnover_rate": item.turnover_rate,
            "pe_ttm": item.pe_ttm,
            "pb": item.pb,
            "source": "carry",
        }
        for item in rows
    ]
    return await upsert_rows(
        db, DailyBasic, payload, ["symbol", "trade_date"]
    )


async def refresh_snapshot_intraday(db: AsyncSession, trade_date: date) -> int:
    """用最新盘中快照刷新当日选股快照的价量字段。

    只更新 close / pct_chg / amount，不重算 5 日、20 日收益和财务指标，
    因此可以在盘中高频调用，让榜单和看板跟随行情流动。
    """

    intraday = (
        await db.scalars(
            select(IntradaySnapshot).where(
                IntradaySnapshot.trade_date == trade_date
            )
        )
    ).all()
    params = [
        {
            "b_trade_date": trade_date,
            "b_symbol": item.symbol,
            "v_close": item.latest_price,
            "v_pct_chg": item.pct_chg,
            "v_amount": item.amount,
            "v_price_date": item.trade_date,
        }
        for item in intraday
        if item.latest_price is not None
    ]
    if not params:
        return 0

    table = StockDailySnapshot.__table__
    stmt = (
        table.update()
        .where(
            table.c.trade_date == bindparam("b_trade_date"),
            table.c.symbol == bindparam("b_symbol"),
        )
        .values(
            close=bindparam("v_close"),
            pct_chg=bindparam("v_pct_chg"),
            amount=bindparam("v_amount"),
            price_date=bindparam("v_price_date"),
        )
    )
    await db.execute(stmt, params)
    await db.commit()
    return len(params)
