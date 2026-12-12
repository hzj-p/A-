"""从数据库读取行情、快照与 K 线。

接口层优先读数据库；数据库为空时再回退到 mock，方便无 token 启动。
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import (
    Announcement,
    BlockTrade,
    ConvertibleBondSnapshot,
    DailyBasic,
    DailyQuote,
    DividendPlan,
    DragonTigerDetail,
    DragonTigerSeat,
    EtfSnapshot,
    FinancialReport,
    IndexQuote,
    IndustryFundFlow,
    IntradaySnapshot,
    MarginDetail,
    MinuteQuote,
    NorthboundFlow,
    NorthboundHolding,
    PledgeSnapshot,
    ReitSnapshot,
    Security,
    ShareholderCount,
    StockDailySnapshot,
    UnlockEvent,
)

METRIC_FIELDS = {
    "pct_chg",
    "amount",
    "turnover_rate",
    "total_mv",
    "ret_5d",
    "ret_20d",
    "ret_60d",
    "volume_ratio",
    "amplitude",
    "dividend_yield",
    "pledge_ratio",
    "holder_num_change_ratio",
    "margin_balance",
    "margin_net_buy",
    "northbound_hold_market_cap",
    "northbound_hold_ratio",
}
CHINA_TZ = timezone(timedelta(hours=8))


def _float(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


def _pct_change(
    current: Decimal | None, base: Decimal | None
) -> Decimal | None:
    if current is None or base is None or base == 0:
        return None
    return (current / base - Decimal(1)) * Decimal(100)


def _adjusted_price(value: Decimal | None, ratio: Decimal) -> float | None:
    return float(value * ratio) if value is not None else None


def _beijing_iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(CHINA_TZ).isoformat()


async def latest_snapshot_date(db: AsyncSession) -> date | None:
    return await db.scalar(select(func.max(StockDailySnapshot.trade_date)))


async def get_data_status(db: AsyncSession) -> dict[str, Any]:
    tables = {
        "securities": Security,
        "daily_quotes": DailyQuote,
        "daily_basic": DailyBasic,
        "financial_reports": FinancialReport,
        "announcements": Announcement,
        "index_quotes": IndexQuote,
        "minute_quotes": MinuteQuote,
        "intraday_snapshot": IntradaySnapshot,
        "stock_daily_snapshot": StockDailySnapshot,
        "margin_details": MarginDetail,
        "northbound_flows": NorthboundFlow,
        "northbound_holdings": NorthboundHolding,
        "dragon_tiger_details": DragonTigerDetail,
        "block_trades": BlockTrade,
        "shareholder_counts": ShareholderCount,
        "dividend_plans": DividendPlan,
        "unlock_events": UnlockEvent,
        "pledge_snapshots": PledgeSnapshot,
        "etf_snapshots": EtfSnapshot,
        "reit_snapshots": ReitSnapshot,
        "convertible_bond_snapshots": ConvertibleBondSnapshot,
        "industry_fund_flows": IndustryFundFlow,
    }
    counts: dict[str, int] = {}
    for name, model in tables.items():
        counts[name] = int(
            await db.scalar(select(func.count()).select_from(model)) or 0
        )

    sources = (
        await db.scalars(select(DailyQuote.source).distinct())
    ).all()
    latest_quote = await db.scalar(select(func.max(DailyQuote.trade_date)))
    latest_snapshot = await db.scalar(
        select(func.max(StockDailySnapshot.trade_date))
    )
    latest_intraday = await db.scalar(
        select(func.max(IntradaySnapshot.trade_date))
    )

    return {
        "database": "postgresql"
        if settings.database_url.startswith("postgresql")
        else "sqlite",
        "database_url": settings.database_url.split("@")[-1],
        "tables": counts,
        "sources": list(sources),
        "latest_quote_date": latest_quote.isoformat() if latest_quote else None,
        "latest_snapshot_date": latest_snapshot.isoformat()
        if latest_snapshot
        else None,
        "latest_intraday_date": latest_intraday.isoformat()
        if latest_intraday
        else None,
    }


async def compare_stocks_from_db(
    db: AsyncSession,
    symbols: list[str],
    days: int = 120,
    adjust: str = "qfq",
) -> dict[str, Any] | None:
    normalized = list(
        dict.fromkeys(item.strip().upper() for item in symbols if item.strip())
    )[:6]
    if len(normalized) < 2:
        return None

    latest = await latest_snapshot_date(db)
    if latest is None:
        return None

    start = latest - timedelta(days=max(days * 2, 120))
    quotes = (
        await db.scalars(
            select(DailyQuote)
            .where(
                DailyQuote.symbol.in_(normalized),
                DailyQuote.trade_date <= latest,
                DailyQuote.trade_date >= start,
            )
            .order_by(DailyQuote.symbol.asc(), DailyQuote.trade_date.asc())
        )
    ).all()

    by_symbol: dict[str, list[DailyQuote]] = defaultdict(list)
    for quote in quotes:
        by_symbol[quote.symbol].append(quote)

    snapshots = (
        await db.scalars(
            select(StockDailySnapshot).where(
                StockDailySnapshot.trade_date == latest,
                StockDailySnapshot.symbol.in_(normalized),
            )
        )
    ).all()
    snapshot_map = {row.symbol: row for row in snapshots}

    date_sets = [
        {quote.trade_date for quote in by_symbol.get(symbol, [])}
        for symbol in normalized
        if by_symbol.get(symbol)
    ]
    if not date_sets:
        return None
    common_dates = sorted(set.intersection(*date_sets))[-days:]
    if len(common_dates) < 2:
        return None

    stocks = []
    missing: list[str] = []
    for symbol in normalized:
        series = by_symbol.get(symbol, [])
        if not series:
            missing.append(symbol)
            continue
        close_by_date = {
            quote.trade_date: quote.close
            for quote in series
            if quote.close is not None
        }
        factor_by_date = {
            quote.trade_date: (quote.adj_factor or Decimal(1))
            for quote in series
        }
        latest_factor = factor_by_date.get(series[-1].trade_date) or Decimal(1)
        adjusted: dict[date, Decimal] = {}
        for trade_date, close in close_by_date.items():
            factor = factor_by_date.get(trade_date) or Decimal(1)
            if adjust == "qfq" and latest_factor != 0:
                adjusted[trade_date] = close * factor / latest_factor
            elif adjust == "hfq":
                adjusted[trade_date] = close * factor
            else:
                adjusted[trade_date] = close

        base = adjusted.get(common_dates[0])
        if base is None or base == 0:
            missing.append(symbol)
            continue
        points = [
            {
                "date": trade_date.isoformat(),
                "value": round(float(adjusted[trade_date] / base * 100), 4),
            }
            for trade_date in common_dates
            if trade_date in adjusted
        ]
        if len(points) < 2:
            missing.append(symbol)
            continue

        snapshot = snapshot_map.get(symbol)
        stocks.append(
            {
                "symbol": symbol,
                "name": snapshot.name if snapshot else symbol,
                "latest_price": _float(snapshot.close) if snapshot else None,
                "pct_chg": _float(snapshot.pct_chg) if snapshot else None,
                "pe_ttm": _float(snapshot.pe_ttm) if snapshot else None,
                "pb": _float(snapshot.pb) if snapshot else None,
                "roe": _float(snapshot.roe) if snapshot else None,
                "revenue_yoy": _float(snapshot.revenue_yoy) if snapshot else None,
                "net_profit_yoy": _float(snapshot.net_profit_yoy)
                if snapshot
                else None,
                "total_mv": _float(snapshot.total_mv) if snapshot else None,
                "series": points,
            }
        )

    if len(stocks) < 2:
        return None
    return {
        "trade_date": latest.isoformat(),
        "days": len(common_dates),
        "adjust": adjust,
        "stocks": stocks,
        "missing": missing,
    }


def _build_group_overview(
    rows: list[StockDailySnapshot],
    label_key: str,
    getter,
) -> list[dict[str, Any]]:
    groups: dict[str, list[StockDailySnapshot]] = defaultdict(list)
    for row in rows:
        groups[getter(row) or "其他"].append(row)

    items = []
    for label, group in groups.items():
        advances = sum(
            1 for row in group if row.pct_chg is not None and row.pct_chg > 0
        )
        declines = sum(
            1 for row in group if row.pct_chg is not None and row.pct_chg < 0
        )
        values = [float(row.pct_chg) for row in group if row.pct_chg is not None]
        amount = sum(float(row.amount or 0) for row in group)
        total_mv = sum(float(row.total_mv or 0) for row in group)
        top = sorted(
            group,
            key=lambda row: float(row.pct_chg or -999),
            reverse=True,
        )[:5]
        items.append(
            {
                label_key: label,
                "count": len(group),
                "advances": advances,
                "declines": declines,
                "flats": len(group) - advances - declines,
                "avg_pct_chg": round(sum(values) / len(values), 4)
                if values
                else None,
                "amount": amount,
                "total_mv": total_mv,
                "top": [
                    {
                        "symbol": row.symbol,
                        "name": row.name,
                        "latest_price": _float(row.close),
                        "pct_chg": _float(row.pct_chg),
                        "total_mv": _float(row.total_mv),
                    }
                    for row in top
                ],
            }
        )

    items.sort(key=lambda item: item["count"], reverse=True)
    return items


async def _load_latest_snapshot(
    db: AsyncSession,
) -> tuple[date, list[StockDailySnapshot]] | None:
    trade_date = await latest_snapshot_date(db)
    if trade_date is None:
        return None
    rows = (
        await db.scalars(
            select(StockDailySnapshot).where(
                StockDailySnapshot.trade_date == trade_date
            )
        )
    ).all()
    if not rows:
        return None
    return trade_date, list(rows)


async def get_sector_overview_from_db(
    db: AsyncSession,
) -> dict[str, Any] | None:
    loaded = await _load_latest_snapshot(db)
    if loaded is None:
        return None
    trade_date, rows = loaded
    return {
        "trade_date": trade_date.isoformat(),
        "items": _build_group_overview(
            rows, "board", lambda row: row.board
        ),
    }


async def get_industry_overview_from_db(
    db: AsyncSession,
) -> dict[str, Any] | None:
    loaded = await _load_latest_snapshot(db)
    if loaded is None:
        return None
    trade_date, rows = loaded
    return {
        "trade_date": trade_date.isoformat(),
        "items": _build_group_overview(
            rows, "industry", lambda row: row.industry
        ),
    }


async def get_capital_overview_from_db(
    db: AsyncSession,
) -> dict[str, Any] | None:
    flow_date = await db.scalar(select(func.max(NorthboundFlow.trade_date)))
    margin_date = await db.scalar(select(func.max(MarginDetail.trade_date)))
    if flow_date is None and margin_date is None:
        return None

    northbound = None
    flows: list[dict[str, Any]] = []
    if flow_date is not None:
        latest_flows = (
            await db.scalars(
                select(NorthboundFlow).where(
                    NorthboundFlow.trade_date == flow_date
                )
            )
        ).all()
        by_type = {item.mutual_type: item for item in latest_flows}
        northbound = {
            "date": flow_date.isoformat(),
            "turnover": _float(
                by_type["005"].turnover_amount if "005" in by_type else None
            ),
            "sh_turnover": _float(
                by_type["001"].turnover_amount if "001" in by_type else None
            ),
            "sz_turnover": _float(
                by_type["003"].turnover_amount if "003" in by_type else None
            ),
            "southbound_net": _float(
                by_type["006"].net_buy_amount if "006" in by_type else None
            ),
            "net_disclosed": False,
        }

        recent_dates = (
            await db.scalars(
                select(NorthboundFlow.trade_date)
                .distinct()
                .order_by(NorthboundFlow.trade_date.desc())
                .limit(30)
            )
        ).all()
        if recent_dates:
            history_rows = (
                await db.scalars(
                    select(NorthboundFlow)
                    .where(
                        NorthboundFlow.trade_date.in_(recent_dates),
                        NorthboundFlow.mutual_type.in_(["005", "006"]),
                    )
                    .order_by(NorthboundFlow.trade_date.asc())
                )
            ).all()
            history_by_date: dict[date, dict[str, Any]] = {}
            for item in history_rows:
                entry = history_by_date.setdefault(
                    item.trade_date,
                    {
                        "trade_date": item.trade_date.isoformat(),
                        "northbound_turnover": None,
                        "southbound_net": None,
                    },
                )
                if item.mutual_type == "005":
                    entry["northbound_turnover"] = _float(
                        item.turnover_amount
                    )
                elif item.mutual_type == "006":
                    entry["southbound_net"] = _float(item.net_buy_amount)
            flows = list(history_by_date.values())

    margin = None
    top_margin: list[dict[str, Any]] = []
    if margin_date is not None:
        summary = (
            await db.execute(
                select(
                    func.count(MarginDetail.symbol),
                    func.sum(MarginDetail.financing_balance),
                    func.sum(MarginDetail.securities_balance),
                    func.sum(MarginDetail.total_balance),
                    func.sum(MarginDetail.financing_net_buy),
                ).where(MarginDetail.trade_date == margin_date)
            )
        ).one()
        margin = {
            "date": margin_date.isoformat(),
            "count": int(summary[0] or 0),
            "financing_balance": _float(summary[1]),
            "securities_balance": _float(summary[2]),
            "total_balance": _float(summary[3]),
            "financing_net_buy": _float(summary[4]),
        }
        top_rows = (
            await db.scalars(
                select(MarginDetail)
                .join(Security, Security.symbol == MarginDetail.symbol)
                .where(MarginDetail.trade_date == margin_date)
                .order_by(MarginDetail.financing_net_buy.desc())
                .limit(10)
            )
        ).all()
        top_margin = [
            {
                "symbol": row.symbol,
                "name": row.name,
                "financing_balance": _float(row.financing_balance),
                "financing_net_buy": _float(row.financing_net_buy),
                "pct_chg": _float(row.pct_chg),
            }
            for row in top_rows
        ]

    return {
        "trade_date": (flow_date or margin_date).isoformat(),
        "northbound": northbound,
        "margin": margin,
        "top_margin_net_buy": top_margin,
        "history": flows,
    }


async def get_dragon_tiger_from_db(
    db: AsyncSession, limit: int = 30
) -> dict[str, Any] | None:
    trade_date = await db.scalar(
        select(func.max(DragonTigerDetail.trade_date))
    )
    if trade_date is None:
        return None
    rows = (
        await db.scalars(
            select(DragonTigerDetail)
            .where(DragonTigerDetail.trade_date == trade_date)
            .order_by(DragonTigerDetail.net_amount.desc())
        )
    ).all()
    return {
        "trade_date": trade_date.isoformat(),
        "total": len(rows),
        "net_buy_total": _float(sum((row.net_amount or 0) for row in rows)),
        "rows": [
            {
                "symbol": row.symbol,
                "name": row.name,
                "close": _float(row.close),
                "pct_chg": _float(row.pct_chg),
                "turnover_rate": _float(row.turnover_rate),
                "buy_amount": _float(row.buy_amount),
                "sell_amount": _float(row.sell_amount),
                "net_amount": _float(row.net_amount),
                "deal_amount": _float(row.deal_amount),
                "explanation": row.explanation,
            }
            for row in rows[:limit]
        ],
    }


async def get_block_trades_from_db(
    db: AsyncSession, limit: int = 30
) -> dict[str, Any] | None:
    trade_date = await db.scalar(select(func.max(BlockTrade.trade_date)))
    if trade_date is None:
        return None
    rows = (
        await db.scalars(
            select(BlockTrade)
            .where(BlockTrade.trade_date == trade_date)
            .order_by(BlockTrade.deal_amount.desc())
        )
    ).all()
    return {
        "trade_date": trade_date.isoformat(),
        "total": len(rows),
        "deal_amount_total": _float(
            sum((row.deal_amount or 0) for row in rows)
        ),
        "rows": [
            {
                "symbol": row.symbol,
                "name": row.name,
                "deal_price": _float(row.deal_price),
                "premium_ratio": _float(row.premium_ratio) * 100
                if row.premium_ratio is not None
                else None,
                "deal_volume": row.deal_volume,
                "deal_amount": _float(row.deal_amount),
                "close": _float(row.close),
                "pct_chg": _float(row.pct_chg),
                "buyer_name": row.buyer_name,
                "seller_name": row.seller_name,
            }
            for row in rows[:limit]
        ],
    }


async def get_shareholders_from_db(
    db: AsyncSession, limit: int = 50
) -> dict[str, Any] | None:
    latest = await db.scalar(select(func.max(ShareholderCount.end_date)))
    if latest is None:
        return None
    rows = (
        await db.scalars(
            select(ShareholderCount)
            .order_by(
                ShareholderCount.end_date.desc(),
                ShareholderCount.holder_num_ratio.asc(),
            )
            .limit(limit)
        )
    ).all()
    return {
        "end_date": latest.isoformat(),
        "items": [
            {
                "symbol": row.symbol,
                "name": row.name,
                "end_date": row.end_date.isoformat(),
                "holder_num": row.holder_num,
                "prev_holder_num": row.prev_holder_num,
                "holder_num_change": row.holder_num_change,
                "holder_num_ratio": _float(row.holder_num_ratio),
                "avg_market_cap": _float(row.avg_market_cap),
                "notice_date": row.notice_date.isoformat()
                if row.notice_date
                else None,
            }
            for row in rows
        ],
    }


async def get_dividends_from_db(
    db: AsyncSession, limit: int = 30
) -> dict[str, Any] | None:
    latest_date = await db.scalar(
        select(func.max(DividendPlan.plan_notice_date))
    )
    if latest_date is None:
        return None
    rows = (
        await db.scalars(
            select(DividendPlan)
            .order_by(
                DividendPlan.plan_notice_date.desc(),
                DividendPlan.dividend_yield.desc(),
            )
            .limit(limit)
        )
    ).all()
    return {
        "plan_date": latest_date.isoformat(),
        "rows": [
            {
                "symbol": row.symbol,
                "name": row.name,
                "report_period": row.report_period.isoformat(),
                "plan_notice_date": row.plan_notice_date.isoformat(),
                "ex_dividend_date": row.ex_dividend_date.isoformat()
                if row.ex_dividend_date
                else None,
                "pretax_bonus_per10": _float(row.pretax_bonus_per10),
                "bonus_ratio": _float(row.bonus_ratio),
                "transfer_ratio": _float(row.transfer_ratio),
                "dividend_yield": _float(row.dividend_yield),
                "progress": row.progress,
                "plan_profile": row.plan_profile,
            }
            for row in rows
        ],
    }


async def get_unlocks_from_db(
    db: AsyncSession, days: int = 90, limit: int = 50
) -> dict[str, Any] | None:
    start = date.today()
    end = start + timedelta(days=days)
    rows = (
        await db.scalars(
            select(UnlockEvent)
            .where(
                UnlockEvent.free_date >= start,
                UnlockEvent.free_date <= end,
            )
            .order_by(
                UnlockEvent.free_date.asc(),
                UnlockEvent.total_shares_ratio.desc(),
            )
            .limit(limit)
        )
    ).all()
    if not rows:
        return None
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "rows": [
            {
                "symbol": row.symbol,
                "name": row.name,
                "free_date": row.free_date.isoformat(),
                "batch_holder_num": row.batch_holder_num,
                "free_shares": row.free_shares,
                "lift_market_cap": _float(row.lift_market_cap),
                "free_ratio": _float(row.free_ratio),
                "total_shares_ratio": _float(row.total_shares_ratio),
                "free_shares_type": row.free_shares_type,
            }
            for row in rows
        ],
    }


async def get_pledges_from_db(
    db: AsyncSession, limit: int = 30
) -> dict[str, Any] | None:
    latest = await db.scalar(select(func.max(PledgeSnapshot.trade_date)))
    if latest is None:
        return None
    rows = (
        await db.scalars(
            select(PledgeSnapshot)
            .join(Security, Security.symbol == PledgeSnapshot.symbol)
            .where(PledgeSnapshot.trade_date == latest)
            .order_by(PledgeSnapshot.pledge_ratio.desc())
            .limit(limit)
        )
    ).all()
    return {
        "trade_date": latest.isoformat(),
        "rows": [
            {
                "symbol": row.symbol,
                "name": row.name,
                "pledge_ratio": _float(row.pledge_ratio),
                "pledge_market_cap": _float(row.pledge_market_cap),
                "repurchase_balance": _float(row.repurchase_balance),
                "pledge_deal_num": row.pledge_deal_num,
                "industry": row.industry,
            }
            for row in rows
        ],
    }


async def get_instrument_from_db(
    db: AsyncSession, symbol: str
) -> dict[str, Any] | None:
    symbol = symbol.upper()
    etf = await db.get(EtfSnapshot, symbol)
    if etf is not None:
        return {
            "kind": "etf",
            "symbol": etf.symbol,
            "name": etf.name,
            "price": _float(etf.price),
            "pct_chg": _float(etf.pct_chg),
            "amount": _float(etf.amount),
            "volume": etf.volume,
            "turnover_rate": _float(etf.turnover_rate),
            "total_mv": _float(etf.total_mv),
            "fund_type": etf.fund_type,
            "trade_date": etf.trade_date.isoformat(),
        }
    reit = await db.get(ReitSnapshot, symbol)
    if reit is not None:
        return {
            "kind": "reit",
            "symbol": reit.symbol,
            "name": reit.name,
            "price": _float(reit.price),
            "pct_chg": _float(reit.pct_chg),
            "amount": _float(reit.amount),
            "volume": reit.volume,
            "fund_scale": _float(reit.fund_scale),
            "asset_type": reit.asset_type,
            "exchange": reit.exchange,
            "trade_date": reit.trade_date.isoformat(),
        }
    bond = await db.get(ConvertibleBondSnapshot, symbol)
    if bond is not None:
        return {
            "kind": "bond",
            "symbol": bond.symbol,
            "name": bond.name,
            "price": _float(bond.price),
            "pct_chg": _float(bond.pct_chg),
            "amount": _float(bond.amount),
            "volume": bond.volume,
            "conversion_price": _float(bond.conversion_price),
            "conversion_premium_ratio": _float(
                bond.conversion_premium_ratio
            ),
            "underlying_symbol": bond.underlying_symbol,
            "underlying_name": bond.underlying_name,
            "rating": bond.rating,
            "issue_scale": _float(bond.issue_scale),
            "expire_date": bond.expire_date.isoformat()
            if bond.expire_date
            else None,
            "trade_date": bond.trade_date.isoformat(),
        }
    return None


async def get_etfs_from_db(
    db: AsyncSession, limit: int = 50, fund_type: str | None = None
) -> dict[str, Any] | None:
    conditions = []
    if fund_type:
        conditions.append(EtfSnapshot.fund_type == fund_type)
    rows = (
        await db.scalars(
            select(EtfSnapshot)
            .where(*conditions)
            .order_by(EtfSnapshot.amount.desc())
            .limit(limit)
        )
    ).all()
    if not rows:
        return None
    totals = (
        await db.execute(
            select(
                func.count(EtfSnapshot.symbol),
                func.sum(EtfSnapshot.amount),
                func.sum(EtfSnapshot.total_mv),
            ).where(*conditions)
        )
    ).one()
    return {
        "count": int(totals[0] or 0),
        "total_amount": _float(totals[1]),
        "total_mv": _float(totals[2]),
        "rows": [
            {
                "symbol": row.symbol,
                "name": row.name,
                "price": _float(row.price),
                "pct_chg": _float(row.pct_chg),
                "volume": row.volume,
                "amount": _float(row.amount),
                "turnover_rate": _float(row.turnover_rate),
                "total_mv": _float(row.total_mv),
                "fund_type": row.fund_type,
                "trade_date": row.trade_date.isoformat(),
            }
            for row in rows
        ],
    }


async def get_reits_from_db(
    db: AsyncSession, limit: int = 50
) -> dict[str, Any] | None:
    total = int(
        await db.scalar(select(func.count()).select_from(ReitSnapshot))
        or 0
    )
    rows = (
        await db.scalars(
            select(ReitSnapshot)
            .order_by(ReitSnapshot.amount.desc())
            .limit(limit)
        )
    ).all()
    if not rows:
        return None
    return {
        "count": total,
        "rows": [
            {
                "symbol": row.symbol,
                "name": row.name,
                "price": _float(row.price),
                "pct_chg": _float(row.pct_chg),
                "volume": row.volume,
                "amount": _float(row.amount),
                "fund_scale": _float(row.fund_scale),
                "asset_type": row.asset_type,
                "exchange": row.exchange,
                "trade_date": row.trade_date.isoformat(),
            }
            for row in rows
        ],
    }


async def get_convertible_bonds_from_db(
    db: AsyncSession, limit: int = 50
) -> dict[str, Any] | None:
    total = int(
        await db.scalar(
            select(func.count()).select_from(ConvertibleBondSnapshot)
        )
        or 0
    )
    rows = (
        await db.scalars(
            select(ConvertibleBondSnapshot)
            .order_by(ConvertibleBondSnapshot.amount.desc())
            .limit(limit)
        )
    ).all()
    if not rows:
        return None
    return {
        "count": total,
        "rows": [
            {
                "symbol": row.symbol,
                "name": row.name,
                "price": _float(row.price),
                "pct_chg": _float(row.pct_chg),
                "volume": row.volume,
                "amount": _float(row.amount),
                "conversion_price": _float(row.conversion_price),
                "conversion_premium_ratio": _float(
                    row.conversion_premium_ratio
                ),
                "underlying_symbol": row.underlying_symbol,
                "underlying_name": row.underlying_name,
                "rating": row.rating,
                "issue_scale": _float(row.issue_scale),
                "expire_date": row.expire_date.isoformat()
                if row.expire_date
                else None,
                "trade_date": row.trade_date.isoformat(),
            }
            for row in rows
        ],
    }


async def get_industry_fund_flow_from_db(
    db: AsyncSession,
    flow_type: str = "broad",
    limit: int = 50,
) -> dict[str, Any] | None:
    latest = await db.scalar(
        select(func.max(IndustryFundFlow.trade_date)).where(
            IndustryFundFlow.flow_type == flow_type
        )
    )
    if latest is None:
        return None
    rows = (
        await db.scalars(
            select(IndustryFundFlow)
            .where(
                IndustryFundFlow.trade_date == latest,
                IndustryFundFlow.flow_type == flow_type,
            )
            .order_by(IndustryFundFlow.net_amount.desc())
            .limit(limit)
        )
    ).all()
    if not rows:
        return None
    base_conditions = (
        IndustryFundFlow.trade_date == latest,
        IndustryFundFlow.flow_type == flow_type,
    )
    total = int(
        await db.scalar(
            select(func.count())
            .select_from(IndustryFundFlow)
            .where(*base_conditions)
        )
        or 0
    )
    inflow = await db.scalar(
        select(func.sum(IndustryFundFlow.net_amount)).where(
            *base_conditions,
            IndustryFundFlow.net_amount > 0,
        )
    )
    outflow = await db.scalar(
        select(func.sum(IndustryFundFlow.net_amount)).where(
            *base_conditions,
            IndustryFundFlow.net_amount < 0,
        )
    )
    return {
        "trade_date": latest.isoformat(),
        "flow_type": flow_type,
        "total": total,
        "net_inflow_total": _float(inflow),
        "net_outflow_total": _float(outflow),
        "rows": [
            {
                "category": row.category,
                "name": row.name,
                "avg_pct_chg": _float(row.avg_pct_chg),
                "in_amount": _float(row.in_amount),
                "out_amount": _float(row.out_amount),
                "net_amount": _float(row.net_amount),
                "net_ratio": _float(row.net_ratio),
                "turnover": _float(row.turnover),
                "leader_symbol": row.leader_symbol,
                "leader_name": row.leader_name,
                "leader_pct_chg": _float(row.leader_pct_chg),
                "leader_net_ratio": _float(row.leader_net_ratio),
            }
            for row in rows
        ],
    }


async def get_market_overview_from_db(
    db: AsyncSession,
) -> dict[str, Any] | None:
    trade_date = await latest_snapshot_date(db)
    if trade_date is None:
        return None

    pct_values = (
        await db.scalars(
            select(StockDailySnapshot.pct_chg).where(
                StockDailySnapshot.trade_date == trade_date
            )
        )
    ).all()
    total = len(pct_values)
    advances = sum(
        1 for value in pct_values if value is not None and value > 0
    )
    declines = sum(
        1 for value in pct_values if value is not None and value < 0
    )
    flats = total - advances - declines

    index_rows = (await db.scalars(select(IndexQuote))).all()
    if not index_rows:
        return None
    latest_by_code: dict[str, IndexQuote] = {}
    for row in sorted(index_rows, key=lambda item: item.trade_date):
        latest_by_code[row.code] = row

    indices = []
    for code in ("SH000001", "SZ399001", "SH000300"):
        row = latest_by_code.get(code)
        if row is None:
            continue
        indices.append(
            {
                "code": row.code,
                "name": row.name,
                "price": _float(row.price) or 0,
                "pct_chg": _float(row.pct_chg) or 0,
                "amount": _float(row.amount) or 0,
            }
        )
    if not indices:
        return None

    return {
        "trade_date": trade_date.isoformat(),
        "quote_level": "eod",
        "indices": indices,
        "breadth": {
            "advances": advances,
            "declines": declines,
            "flats": flats,
            "total": total,
        },
        "note": "指数为最新行情，涨跌家数为最近交易日快照",
    }


async def get_rankings_from_db(
    db: AsyncSession,
    metric: str = "pct_chg",
    mode: str = "eod",
    limit: int = 20,
    exclude_st: bool = True,
) -> dict[str, Any] | None:
    trade_date = await latest_snapshot_date(db)
    if trade_date is None:
        return None

    snapshot_rows = (
        await db.scalars(
            select(StockDailySnapshot).where(
                StockDailySnapshot.trade_date == trade_date
            )
        )
    ).all()
    if not snapshot_rows:
        return None

    intraday_map: dict[str, IntradaySnapshot] = {}
    warning = None
    if mode == "intraday":
        intraday_rows = (
            await db.scalars(
                select(IntradaySnapshot).where(
                    IntradaySnapshot.trade_date == trade_date
                )
            )
        ).all()
        intraday_map = {row.symbol: row for row in intraday_rows}
        if not intraday_map:
            warning = "盘中数据不可用，已回退日终"
            mode = "eod"

    rows: list[dict[str, Any]] = []
    for item in snapshot_rows:
        if exclude_st and item.is_st:
            continue
        if item.trade_status != "trading":
            continue

        intraday = intraday_map.get(item.symbol)
        latest_price = intraday.latest_price if intraday else item.close
        pct_chg = intraday.pct_chg if intraday else item.pct_chg
        amount = intraday.amount if intraday else item.amount
        quote_level = intraday.quote_level if intraday else "eod"
        source = intraday.source if intraday else item.source
        price_time = (
            _beijing_iso(intraday.price_time)
            if intraday
            else f"{trade_date.isoformat()}T15:00:00+08:00"
        )

        rows.append(
            {
                "symbol": item.symbol,
                "code": item.symbol.split(".")[0],
                "name": item.name,
                "market": item.market,
                "board": item.board,
                "industry": item.industry,
                "is_st": item.is_st,
                "trade_status": item.trade_status,
                "latest_price": _float(latest_price),
                "close": _float(latest_price),
                "pct_chg": _float(pct_chg),
                "amount": _float(amount),
                "turnover_rate": _float(item.turnover_rate),
                "total_mv": _float(item.total_mv),
                "circ_mv": _float(item.circ_mv),
                "pe_ttm": _float(item.pe_ttm),
                "pb": _float(item.pb),
                "roe": _float(item.roe),
                "revenue_yoy": _float(item.revenue_yoy),
                "net_profit_yoy": _float(item.net_profit_yoy),
                "ret_5d": _float(item.ret_5d),
                "ret_20d": _float(item.ret_20d),
                "ret_60d": _float(item.ret_60d),
                "amplitude": _float(item.amplitude),
                "volume_ratio": _float(item.volume_ratio),
                "high_120d": _float(item.high_120d),
                "low_120d": _float(item.low_120d),
                "avg_amount_20d": _float(item.avg_amount_20d),
                "margin_balance": _float(item.margin_balance),
                "margin_net_buy": _float(item.margin_net_buy),
                "northbound_hold_market_cap": _float(
                    item.northbound_hold_market_cap
                ),
                "northbound_hold_ratio": _float(item.northbound_hold_ratio),
                "holder_num": item.holder_num,
                "holder_num_change_ratio": _float(
                    item.holder_num_change_ratio
                ),
                "holder_num_date": item.holder_num_date.isoformat()
                if item.holder_num_date
                else None,
                "dividend_yield": _float(item.dividend_yield),
                "pledge_ratio": _float(item.pledge_ratio),
                "next_unlock_date": item.next_unlock_date.isoformat()
                if item.next_unlock_date
                else None,
                "next_unlock_ratio": _float(item.next_unlock_ratio),
                "price_time": price_time,
                "quote_level": quote_level,
                "source": source,
            }
        )

    sort_field = metric if metric in METRIC_FIELDS else "pct_chg"
    rows.sort(
        key=lambda row: (
            row.get(sort_field) is None,
            -(row.get(sort_field) or 0),
            row["symbol"],
        )
    )
    total = len(rows)
    rows = rows[:limit]

    return {
        "trade_date": trade_date.isoformat(),
        "mode": mode,
        "quote_level": "minute" if intraday_map else "eod",
        "price_time": rows[0]["price_time"]
        if rows
        else f"{trade_date.isoformat()}T15:00:00+08:00",
        "source": rows[0]["source"] if rows else "unknown",
        "total": total,
        "rows": rows,
        "warnings": [warning] if warning else [],
    }


async def get_stock_from_db(
    db: AsyncSession, symbol: str
) -> dict[str, Any] | None:
    trade_date = await latest_snapshot_date(db)
    if trade_date is None:
        return None

    item = await db.scalar(
        select(StockDailySnapshot).where(
            StockDailySnapshot.trade_date == trade_date,
            StockDailySnapshot.symbol == symbol.upper(),
        )
    )
    if item is None:
        return None

    intraday = await db.get(
        IntradaySnapshot, (trade_date, symbol.upper())
    )
    security = await db.get(Security, item.symbol)
    latest_price = intraday.latest_price if intraday else item.close
    pct_chg = intraday.pct_chg if intraday else item.pct_chg
    amount = intraday.amount if intraday else item.amount
    price_time = (
        _beijing_iso(intraday.price_time)
        if intraday
        else f"{trade_date.isoformat()}T15:00:00+08:00"
    )

    return {
        "symbol": item.symbol,
        "code": item.symbol.split(".")[0],
        "name": item.name,
        "market": item.market,
        "board": item.board,
        "industry": item.industry
        or (security.industry if security else None),
        "industry_detail": security.industry_detail if security else None,
        "main_business": security.main_business if security else None,
        "province": security.province if security else None,
        "is_st": item.is_st,
        "trade_status": item.trade_status,
        "latest_price": _float(latest_price),
        "pct_chg": _float(pct_chg),
        "amount": _float(amount),
        "turnover_rate": _float(item.turnover_rate),
        "total_mv": _float(item.total_mv),
        "circ_mv": _float(item.circ_mv),
        "pe_ttm": _float(item.pe_ttm),
        "pb": _float(item.pb),
        "roe": _float(item.roe),
        "revenue_yoy": _float(item.revenue_yoy),
        "net_profit_yoy": _float(item.net_profit_yoy),
        "ret_5d": _float(item.ret_5d),
        "ret_20d": _float(item.ret_20d),
        "ret_60d": _float(item.ret_60d),
        "amplitude": _float(item.amplitude),
        "volume_ratio": _float(item.volume_ratio),
        "high_120d": _float(item.high_120d),
        "low_120d": _float(item.low_120d),
        "avg_amount_20d": _float(item.avg_amount_20d),
        "margin_balance": _float(item.margin_balance),
        "margin_net_buy": _float(item.margin_net_buy),
        "margin_date": item.margin_date.isoformat()
        if item.margin_date
        else None,
        "northbound_hold_market_cap": _float(
            item.northbound_hold_market_cap
        ),
        "northbound_hold_ratio": _float(item.northbound_hold_ratio),
        "northbound_date": item.northbound_date.isoformat()
        if item.northbound_date
        else None,
        "holder_num": item.holder_num,
        "holder_num_change_ratio": _float(item.holder_num_change_ratio),
        "holder_num_date": item.holder_num_date.isoformat()
        if item.holder_num_date
        else None,
        "dividend_yield": _float(item.dividend_yield),
        "pledge_ratio": _float(item.pledge_ratio),
        "next_unlock_date": item.next_unlock_date.isoformat()
        if item.next_unlock_date
        else None,
        "next_unlock_ratio": _float(item.next_unlock_ratio),
        "price_time": price_time,
        "quote_level": intraday.quote_level if intraday else "eod",
        "source": intraday.source if intraday else item.source,
        "trade_date": trade_date.isoformat(),
        "financials": {
            "report_period": None,
            "roe": _float(item.roe),
            "revenue_yoy": _float(item.revenue_yoy),
            "net_profit_yoy": _float(item.net_profit_yoy),
        },
    }


async def get_stock_profile_from_db(
    db: AsyncSession, symbol: str
) -> dict[str, Any] | None:
    """个股研究档案：一次返回行情、财务、公告和同行业样本。"""

    stock = await get_stock_from_db(db, symbol)
    if stock is None:
        return None

    financials = await get_financials_from_db(db, symbol)
    announcements = await get_announcements_from_db(db, symbol, limit=8)

    peers: list[dict[str, Any]] = []
    industry = stock.get("industry")
    if industry:
        trade_date = await latest_snapshot_date(db)
        if trade_date is not None:
            rows = (
                await db.scalars(
                    select(StockDailySnapshot)
                    .where(
                        StockDailySnapshot.trade_date == trade_date,
                        StockDailySnapshot.industry == industry,
                        StockDailySnapshot.symbol != stock["symbol"],
                    )
                    .order_by(StockDailySnapshot.total_mv.desc())
                    .limit(8)
                )
            ).all()
            peers = [
                {
                    "symbol": row.symbol,
                    "name": row.name,
                    "latest_price": _float(row.close),
                    "pct_chg": _float(row.pct_chg),
                    "total_mv": _float(row.total_mv),
                    "pe_ttm": _float(row.pe_ttm),
                }
                for row in rows
            ]

    margin = await db.scalar(
        select(MarginDetail)
        .where(MarginDetail.symbol == stock["symbol"])
        .order_by(MarginDetail.trade_date.desc())
        .limit(1)
    )
    northbound = await db.scalar(
        select(NorthboundHolding)
        .where(NorthboundHolding.symbol == stock["symbol"])
        .order_by(NorthboundHolding.trade_date.desc())
        .limit(1)
    )
    dragon_tiger = (
        await db.scalars(
            select(DragonTigerDetail)
            .where(DragonTigerDetail.symbol == stock["symbol"])
            .order_by(DragonTigerDetail.trade_date.desc())
            .limit(10)
        )
    ).all()
    seat_date = await db.scalar(
        select(func.max(DragonTigerSeat.trade_date)).where(
            DragonTigerSeat.symbol == stock["symbol"]
        )
    )
    dragon_tiger_seats = []
    if seat_date is not None:
        dragon_tiger_seats = (
            await db.scalars(
                select(DragonTigerSeat)
                .where(
                    DragonTigerSeat.symbol == stock["symbol"],
                    DragonTigerSeat.trade_date == seat_date,
                )
                .order_by(DragonTigerSeat.side, DragonTigerSeat.rank)
            )
        ).all()
    block_trades = (
        await db.scalars(
            select(BlockTrade)
            .where(BlockTrade.symbol == stock["symbol"])
            .order_by(BlockTrade.trade_date.desc())
            .limit(10)
        )
    ).all()
    shareholder = await db.get(ShareholderCount, stock["symbol"])
    dividends = (
        await db.scalars(
            select(DividendPlan)
            .where(DividendPlan.symbol == stock["symbol"])
            .order_by(DividendPlan.plan_notice_date.desc())
            .limit(6)
        )
    ).all()
    unlocks = (
        await db.scalars(
            select(UnlockEvent)
            .where(
                UnlockEvent.symbol == stock["symbol"],
                UnlockEvent.free_date >= date.today(),
            )
            .order_by(UnlockEvent.free_date.asc())
            .limit(6)
        )
    ).all()
    pledge = await db.scalar(
        select(PledgeSnapshot)
        .where(PledgeSnapshot.symbol == stock["symbol"])
        .order_by(PledgeSnapshot.trade_date.desc())
        .limit(1)
    )

    return {
        **stock,
        "financials": financials or stock["financials"],
        "announcements": announcements,
        "industry_peers": peers,
        "margin": {
            "trade_date": margin.trade_date.isoformat() if margin else None,
            "financing_balance": _float(margin.financing_balance)
            if margin
            else None,
            "securities_balance": _float(margin.securities_balance)
            if margin
            else None,
            "total_balance": _float(margin.total_balance) if margin else None,
            "financing_buy": _float(margin.financing_buy) if margin else None,
            "financing_repay": _float(margin.financing_repay)
            if margin
            else None,
            "financing_net_buy": _float(margin.financing_net_buy)
            if margin
            else None,
            "financing_balance_ratio": _float(margin.financing_balance_ratio)
            if margin
            else None,
        },
        "northbound": {
            "trade_date": northbound.trade_date.isoformat()
            if northbound
            else None,
            "hold_shares": northbound.hold_shares if northbound else None,
            "hold_market_cap": _float(northbound.hold_market_cap)
            if northbound
            else None,
            "hold_shares_ratio": _float(northbound.hold_shares_ratio)
            if northbound
            else None,
            "free_shares_ratio": _float(northbound.free_shares_ratio)
            if northbound
            else None,
        },
        "shareholder": {
            "end_date": shareholder.end_date.isoformat()
            if shareholder
            else None,
            "holder_num": shareholder.holder_num if shareholder else None,
            "prev_holder_num": shareholder.prev_holder_num
            if shareholder
            else None,
            "holder_num_change": shareholder.holder_num_change
            if shareholder
            else None,
            "holder_num_ratio": _float(shareholder.holder_num_ratio)
            if shareholder
            else None,
            "avg_market_cap": _float(shareholder.avg_market_cap)
            if shareholder
            else None,
            "notice_date": shareholder.notice_date.isoformat()
            if shareholder and shareholder.notice_date
            else None,
        },
        "dragon_tiger": [
            {
                "trade_date": row.trade_date.isoformat(),
                "net_amount": _float(row.net_amount),
                "buy_amount": _float(row.buy_amount),
                "sell_amount": _float(row.sell_amount),
                "deal_amount": _float(row.deal_amount),
                "pct_chg": _float(row.pct_chg),
                "explanation": row.explanation,
            }
            for row in dragon_tiger
        ],
        "dragon_tiger_seats": [
            {
                "trade_date": row.trade_date.isoformat(),
                "side": row.side,
                "rank": row.rank,
                "department": row.department,
                "buy_amount": _float(row.buy_amount),
                "sell_amount": _float(row.sell_amount),
                "net_amount": _float(row.net_amount),
            }
            for row in dragon_tiger_seats
        ],
        "block_trades": [
            {
                "trade_date": row.trade_date.isoformat(),
                "deal_price": _float(row.deal_price),
                "premium_ratio": _float(row.premium_ratio) * 100
                if row.premium_ratio is not None
                else None,
                "deal_volume": row.deal_volume,
                "deal_amount": _float(row.deal_amount),
                "buyer_name": row.buyer_name,
                "seller_name": row.seller_name,
            }
            for row in block_trades
        ],
        "dividends": [
            {
                "report_period": row.report_period.isoformat(),
                "plan_notice_date": row.plan_notice_date.isoformat(),
                "ex_dividend_date": row.ex_dividend_date.isoformat()
                if row.ex_dividend_date
                else None,
                "pretax_bonus_per10": _float(row.pretax_bonus_per10),
                "bonus_ratio": _float(row.bonus_ratio),
                "transfer_ratio": _float(row.transfer_ratio),
                "dividend_yield": _float(row.dividend_yield),
                "progress": row.progress,
                "plan_profile": row.plan_profile,
            }
            for row in dividends
        ],
        "unlocks": [
            {
                "free_date": row.free_date.isoformat(),
                "batch_holder_num": row.batch_holder_num,
                "free_shares": row.free_shares,
                "lift_market_cap": _float(row.lift_market_cap),
                "free_ratio": _float(row.free_ratio),
                "total_shares_ratio": _float(row.total_shares_ratio),
                "free_shares_type": row.free_shares_type,
            }
            for row in unlocks
        ],
        "pledge": {
            "trade_date": pledge.trade_date.isoformat() if pledge else None,
            "pledge_ratio": _float(pledge.pledge_ratio) if pledge else None,
            "pledge_market_cap": _float(pledge.pledge_market_cap)
            if pledge
            else None,
            "repurchase_balance": _float(pledge.repurchase_balance)
            if pledge
            else None,
            "pledge_deal_num": pledge.pledge_deal_num if pledge else None,
        },
    }


async def get_kline_from_db(
    db: AsyncSession,
    symbol: str,
    limit: int = 120,
    adjust: str = "none",
) -> list[dict[str, Any]]:
    items = (
        await db.scalars(
            select(DailyQuote)
            .where(DailyQuote.symbol == symbol.upper())
            .order_by(DailyQuote.trade_date.desc())
            .limit(limit)
        )
    ).all()
    if not items:
        return []

    items = list(reversed(items))
    latest_factor = items[-1].adj_factor or Decimal(1)
    bars = []
    for item in items:
        factor = item.adj_factor or Decimal(1)
        ratio = Decimal(1)
        if adjust == "qfq" and latest_factor != 0:
            ratio = factor / latest_factor
        elif adjust == "hfq":
            ratio = factor

        bars.append(
            {
                "date": item.trade_date.isoformat(),
                "open": _adjusted_price(item.open, ratio),
                "high": _adjusted_price(item.high, ratio),
                "low": _adjusted_price(item.low, ratio),
                "close": _adjusted_price(item.close, ratio),
                "volume": item.volume,
                "amount": _float(item.amount),
            }
        )
    return bars


async def get_minute_kline_from_db(
    db: AsyncSession,
    symbol: str,
    limit: int = 600,
) -> list[dict[str, Any]]:
    items = (
        await db.scalars(
            select(MinuteQuote)
            .where(MinuteQuote.symbol == symbol.upper())
            .order_by(MinuteQuote.bar_time.desc())
            .limit(limit)
        )
    ).all()
    items = list(reversed(items))
    return [
        {
            "date": _beijing_iso(item.bar_time).replace("T", " ")[:19],
            "open": _float(item.open),
            "high": _float(item.high),
            "low": _float(item.low),
            "close": _float(item.close),
            "volume": item.volume,
            "amount": _float(item.amount),
            "source": item.source,
        }
        for item in items
    ]


async def get_financials_from_db(
    db: AsyncSession, symbol: str
) -> dict[str, Any] | None:
    trade_date = await latest_snapshot_date(db)
    if trade_date is None:
        return None
    item = await db.scalar(
        select(StockDailySnapshot).where(
            StockDailySnapshot.trade_date == trade_date,
            StockDailySnapshot.symbol == symbol.upper(),
        )
    )
    if item is None:
        return None

    report = await db.scalar(
        select(FinancialReport)
        .where(
            FinancialReport.symbol == symbol.upper(),
            FinancialReport.announce_date <= trade_date,
        )
        .order_by(
            FinancialReport.report_period.desc(),
            FinancialReport.announce_date.desc(),
            FinancialReport.revision_no.desc(),
        )
        .limit(1)
    )
    return {
        "symbol": item.symbol,
        "report_period": report.report_period.isoformat() if report else None,
        "announce_date": report.announce_date.isoformat()
        if report and report.announce_date
        else None,
        "roe": _float(report.roe if report else item.roe),
        "revenue_yoy": _float(report.revenue_yoy if report else item.revenue_yoy),
        "net_profit_yoy": _float(
            report.net_profit_yoy if report else item.net_profit_yoy
        ),
        "pe_ttm": _float(item.pe_ttm),
        "pb": _float(item.pb),
    }


async def get_financial_history_from_db(
    db: AsyncSession, symbol: str, periods: int = 8
) -> dict[str, Any] | None:
    rows = (
        await db.scalars(
            select(FinancialReport)
            .where(FinancialReport.symbol == symbol.upper())
            .order_by(
                FinancialReport.report_period.desc(),
                FinancialReport.announce_date.desc(),
                FinancialReport.revision_no.desc(),
            )
        )
    ).all()
    if not rows:
        return None

    latest_by_period: dict[date, FinancialReport] = {}
    for row in rows:
        latest_by_period.setdefault(row.report_period, row)
    ordered = sorted(latest_by_period.values(), key=lambda row: row.report_period)
    ordered = ordered[-max(1, periods) :]

    by_type = {(row.report_period.year, row.report_type): row for row in ordered}
    single: dict[date, tuple[Decimal | None, Decimal | None]] = {}
    for row in ordered:
        year = row.report_period.year
        revenue = row.revenue
        profit = row.net_profit
        if row.report_type == "H1":
            first = by_type.get((year, "Q1"))
            revenue = revenue - first.revenue if first and first.revenue is not None and revenue is not None else None
            profit = profit - first.net_profit if first and first.net_profit is not None and profit is not None else None
        elif row.report_type == "Q3":
            second = by_type.get((year, "H1"))
            revenue = revenue - second.revenue if second and second.revenue is not None and revenue is not None else None
            profit = profit - second.net_profit if second and second.net_profit is not None and profit is not None else None
        elif row.report_type == "FY":
            third = by_type.get((year, "Q3"))
            revenue = revenue - third.revenue if third and third.revenue is not None and revenue is not None else None
            profit = profit - third.net_profit if third and third.net_profit is not None and profit is not None else None
        single[row.report_period] = (revenue, profit)

    result_rows = []
    previous_single: tuple[Decimal | None, Decimal | None] | None = None
    for row in ordered:
        current = single[row.report_period]
        revenue_qoq = (
            _pct_change(current[0], previous_single[0])
            if previous_single and current[0] is not None and previous_single[0]
            else None
        )
        profit_qoq = (
            _pct_change(current[1], previous_single[1])
            if previous_single and current[1] is not None and previous_single[1]
            else None
        )
        result_rows.append(
            {
                "report_period": row.report_period.isoformat(),
                "report_type": row.report_type,
                "announce_date": row.announce_date.isoformat()
                if row.announce_date
                else None,
                "revenue": _float(row.revenue),
                "net_profit": _float(row.net_profit),
                "single_revenue": _float(current[0]),
                "single_net_profit": _float(current[1]),
                "roe": _float(row.roe),
                "revenue_yoy": _float(row.revenue_yoy),
                "net_profit_yoy": _float(row.net_profit_yoy),
                "revenue_qoq": _float(revenue_qoq),
                "net_profit_qoq": _float(profit_qoq),
            }
        )
        previous_single = current

    return {"symbol": symbol.upper(), "rows": result_rows}


async def search_announcements_from_db(
    db: AsyncSession,
    keyword: str | None = None,
    symbol: str | None = None,
    start: date | None = None,
    end: date | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    conditions = []

    keyword = (keyword or "").strip()
    if keyword:
        conditions.append(Announcement.title.ilike(f"%{keyword}%"))

    if symbol:
        text = symbol.strip().upper()
        if "." in text:
            conditions.append(Announcement.symbol == text)
        else:
            conditions.append(
                Announcement.symbol.like(f"{text}.%")
            )

    if start is not None:
        conditions.append(
            Announcement.announce_time
            >= datetime.combine(
                start, datetime.min.time(), tzinfo=CHINA_TZ
            )
        )
    if end is not None:
        conditions.append(
            Announcement.announce_time
            < datetime.combine(
                end + timedelta(days=1),
                datetime.min.time(),
                tzinfo=CHINA_TZ,
            )
        )

    total = int(
        await db.scalar(
            select(func.count())
            .select_from(Announcement)
            .where(*conditions)
        )
        or 0
    )
    rows = (
        await db.execute(
            select(Announcement, Security.name)
            .outerjoin(Security, Security.symbol == Announcement.symbol)
            .where(*conditions)
            .order_by(Announcement.announce_time.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(item.id),
                "symbol": item.symbol,
                "name": name or item.symbol,
                "title": item.title,
                "announce_time": _beijing_iso(item.announce_time),
                "source": item.source,
                "source_url": item.source_url,
                "category": item.category,
            }
            for item, name in rows
        ],
    }


async def get_announcements_from_db(
    db: AsyncSession, symbol: str, limit: int = 20
) -> list[dict[str, Any]]:
    rows = (
        await db.scalars(
            select(Announcement)
            .where(Announcement.symbol == symbol.upper())
            .order_by(Announcement.announce_time.desc())
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": str(item.id),
            "symbol": item.symbol,
            "title": item.title,
            "announce_time": _beijing_iso(item.announce_time),
            "source": item.source,
            "source_url": item.source_url,
            "category": item.category,
        }
        for item in rows
    ]


def _compare(value: Any, op: str, target: Any, bounds: str = "inclusive") -> bool:
    if value is None:
        return False
    if op == "eq":
        return value == target
    if op == "ne":
        return value != target
    if op == "gt":
        return value > target
    if op == "gte":
        return value >= target
    if op == "lt":
        return value < target
    if op == "lte":
        return value <= target
    if op == "in":
        return value in target
    if op == "not_in":
        return value not in target
    if op == "contains":
        return str(target) in str(value)
    if op == "between" and isinstance(target, list) and len(target) == 2:
        low, high = target
        if bounds == "exclusive":
            return low < value < high
        if bounds == "left_open":
            return low < value <= high
        if bounds == "right_open":
            return low <= value < high
        return low <= value <= high
    return False


async def query_screener_from_db(
    db: AsyncSession,
    dsl: dict[str, Any],
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any] | None:
    rankings = await get_rankings_from_db(
        db,
        metric="total_mv",
        mode="eod",
        limit=10000,
        exclude_st=False,
    )
    if rankings is None:
        return None

    rows = rankings["rows"]
    for item in dsl.get("filters", []):
        field = item.get("field")
        op = item.get("op")
        value = item.get("value")
        bounds = item.get("bounds", "inclusive")
        if not field or not op:
            continue
        rows = [row for row in rows if _compare(row.get(field), op, value, bounds)]

    sort_items = dsl.get("sort") or [{"field": "total_mv", "direction": "desc"}]
    sort_field = sort_items[0].get("field", "total_mv")
    direction = sort_items[0].get("direction", "desc")
    if direction == "desc":
        rows.sort(
            key=lambda row: (
                row.get(sort_field) is None,
                -(row.get(sort_field) or 0),
                row["symbol"],
            )
        )
    else:
        rows.sort(
            key=lambda row: (
                row.get(sort_field) is None,
                row.get(sort_field) or 0,
                row["symbol"],
            )
        )

    total = len(rows)
    start = (max(1, page) - 1) * page_size
    return {
        "trade_date": rankings["trade_date"],
        "snapshot_id": f"db-{rankings['trade_date']}",
        "total": total,
        "page": page,
        "page_size": page_size,
        "rows": rows[start : start + page_size],
        "warnings": rankings["warnings"],
        "missing_count": 0,
        "elapsed_ms": 1,
    }
