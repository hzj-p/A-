"""运维能力：任务批次记录、数据健康检查、失败告警。"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import (
    BlockTrade,
    ConvertibleBondSnapshot,
    DailyQuote,
    DataSyncBatch,
    DividendPlan,
    DragonTigerDetail,
    EtfSnapshot,
    IndustryFundFlow,
    IntradaySnapshot,
    MarginDetail,
    NorthboundFlow,
    NorthboundHolding,
    PledgeSnapshot,
    ReitSnapshot,
    ShareholderCount,
    StockDailySnapshot,
    UnlockEvent,
)
from app.db.session import SessionLocal

logger = logging.getLogger("ops")

FRESHNESS_SPECS: tuple[tuple[str, str, Any, Any, int, bool], ...] = (
    ("daily_quotes", "日线行情", DailyQuote, DailyQuote.trade_date, 5, True),
    (
        "stock_daily_snapshot",
        "日终快照",
        StockDailySnapshot,
        StockDailySnapshot.trade_date,
        5,
        True,
    ),
    (
        "intraday_snapshot",
        "盘中快照",
        IntradaySnapshot,
        IntradaySnapshot.trade_date,
        5,
        False,
    ),
    ("margin_details", "融资融券", MarginDetail, MarginDetail.trade_date, 7, False),
    (
        "northbound_flows",
        "北向成交",
        NorthboundFlow,
        NorthboundFlow.trade_date,
        5,
        False,
    ),
    (
        "northbound_holdings",
        "北向持股",
        NorthboundHolding,
        NorthboundHolding.trade_date,
        130,
        False,
    ),
    (
        "dragon_tiger",
        "龙虎榜",
        DragonTigerDetail,
        DragonTigerDetail.trade_date,
        5,
        False,
    ),
    ("block_trades", "大宗交易", BlockTrade, BlockTrade.trade_date, 5, False),
    (
        "shareholder_counts",
        "股东户数",
        ShareholderCount,
        ShareholderCount.end_date,
        200,
        False,
    ),
    (
        "dividend_plans",
        "分红方案",
        DividendPlan,
        DividendPlan.plan_notice_date,
        60,
        False,
    ),
    ("unlock_events", "限售解禁", UnlockEvent, UnlockEvent.free_date, 400, False),
    (
        "pledge_snapshots",
        "股权质押",
        PledgeSnapshot,
        PledgeSnapshot.trade_date,
        21,
        False,
    ),
    ("etf_snapshots", "ETF 行情", EtfSnapshot, EtfSnapshot.trade_date, 5, False),
    ("reit_snapshots", "REITs 行情", ReitSnapshot, ReitSnapshot.trade_date, 5, False),
    (
        "convertible_bonds",
        "可转债",
        ConvertibleBondSnapshot,
        ConvertibleBondSnapshot.trade_date,
        5,
        False,
    ),
    (
        "industry_fund_flows",
        "行业资金流",
        IndustryFundFlow,
        IndustryFundFlow.trade_date,
        5,
        False,
    ),
)


async def record_batch_start(dataset: str) -> str | None:
    try:
        async with SessionLocal() as db:
            run = DataSyncBatch(dataset=dataset, status="running")
            db.add(run)
            await db.commit()
            await db.refresh(run)
            return run.id
    except Exception:
        logger.exception("记录任务开始失败: %s", dataset)
        return None


async def record_batch_finish(
    batch_id: str | None,
    status: str,
    rows: int = 0,
    error: str | None = None,
) -> None:
    if batch_id is None:
        return
    try:
        async with SessionLocal() as db:
            run = await db.get(DataSyncBatch, batch_id)
            if run is None:
                return
            run.status = status
            run.rows = rows
            run.error = error[:2000] if error else None
            run.finished_at = datetime.now(UTC)
            await db.commit()
    except Exception:
        logger.exception("记录任务结束失败: %s", batch_id)


async def notify_ops(
    level: str,
    title: str,
    message: str,
    context: dict[str, Any] | None = None,
) -> None:
    if level in {"error", "warning"}:
        logger.warning("OPS_ALERT %s %s %s", level, title, message)
    if not settings.alert_webhook_url:
        return
    try:
        async with httpx.AsyncClient(
            timeout=settings.alert_webhook_timeout
        ) as client:
            await client.post(
                settings.alert_webhook_url,
                json={
                    "level": level,
                    "title": title,
                    "message": message,
                    "context": context or {},
                    "app": settings.app_name,
                    "env": settings.app_env,
                    "timestamp": datetime.now(UTC).isoformat(),
                },
            )
    except Exception:
        logger.exception("发送运维告警失败")


async def get_data_health(db: AsyncSession) -> dict[str, Any]:
    today = date.today()
    datasets: list[dict[str, Any]] = []
    overall = "ok"

    for key, label, model, date_column, threshold, core in FRESHNESS_SPECS:
        latest = await db.scalar(select(func.max(date_column)))
        count = int(
            await db.scalar(select(func.count()).select_from(model)) or 0
        )
        if latest is None:
            status = "error" if core else "warning"
            age_days = None
        else:
            age_days = (today - latest).days
            if latest > today:
                age_days = 0
            status = "ok"
            if age_days > threshold:
                status = "warning"
            if core and age_days > threshold + 3:
                status = "error"
        datasets.append(
            {
                "key": key,
                "label": label,
                "latest": latest.isoformat() if latest else None,
                "age_days": age_days,
                "threshold_days": threshold,
                "rows": count,
                "status": status,
                "core": core,
            }
        )
        if status == "error":
            overall = "error"
        elif status == "warning" and overall == "ok":
            overall = "warning"

    snapshot_date = await db.scalar(
        select(func.max(StockDailySnapshot.trade_date))
    )
    coverage = None
    if snapshot_date is not None:
        total, close_n, pct_n, amount_n, industry_n, pe_n = (
            await db.execute(
                select(
                    func.count(StockDailySnapshot.symbol),
                    func.count(StockDailySnapshot.symbol).filter(
                        StockDailySnapshot.close.is_(None)
                    ),
                    func.count(StockDailySnapshot.symbol).filter(
                        StockDailySnapshot.pct_chg.is_(None)
                    ),
                    func.count(StockDailySnapshot.symbol).filter(
                        StockDailySnapshot.amount.is_(None)
                    ),
                    func.count(StockDailySnapshot.symbol).filter(
                        StockDailySnapshot.industry.is_(None)
                    ),
                    func.count(StockDailySnapshot.symbol).filter(
                        StockDailySnapshot.pe_ttm.is_(None)
                    ),
                ).where(StockDailySnapshot.trade_date == snapshot_date)
            )
        ).one()
        total = int(total or 0)
        coverage = {
            "trade_date": snapshot_date.isoformat(),
            "total": total,
            "missing": {
                "close": int(close_n or 0),
                "pct_chg": int(pct_n or 0),
                "amount": int(amount_n or 0),
                "industry": int(industry_n or 0),
                "pe_ttm": int(pe_n or 0),
            },
        }

    runs = (
        await db.scalars(
            select(DataSyncBatch)
            .order_by(DataSyncBatch.started_at.desc())
            .limit(20)
        )
    ).all()

    return {
        "status": overall,
        "generated_at": datetime.now(UTC).isoformat(),
        "datasets": datasets,
        "coverage": coverage,
        "jobs": [
            {
                "id": run.id,
                "dataset": run.dataset,
                "status": run.status,
                "rows": run.rows,
                "error": run.error,
                "started_at": run.started_at.isoformat()
                if run.started_at
                else None,
                "finished_at": run.finished_at.isoformat()
                if run.finished_at
                else None,
            }
            for run in runs
        ],
    }
