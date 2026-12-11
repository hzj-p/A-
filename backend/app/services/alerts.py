"""价格/涨跌幅提醒检查。

由分钟轮询 worker 在每轮结束后调用；触发的提醒写入 triggered_at，
之后不会重复触发，用户重新启用时清除触发时间。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    IntradaySnapshot,
    PriceAlert,
    StockDailySnapshot,
    utcnow,
)


async def _latest_quote(
    db: AsyncSession, symbol: str
) -> tuple[float | None, float | None]:
    intraday = await db.scalar(
        select(IntradaySnapshot)
        .where(IntradaySnapshot.symbol == symbol)
        .order_by(IntradaySnapshot.trade_date.desc())
        .limit(1)
    )
    if intraday is not None:
        price = float(intraday.latest_price) if intraday.latest_price is not None else None
        pct = float(intraday.pct_chg) if intraday.pct_chg is not None else None
        if price is not None:
            return price, pct

    snapshot = await db.scalar(
        select(StockDailySnapshot)
        .where(StockDailySnapshot.symbol == symbol)
        .order_by(StockDailySnapshot.trade_date.desc())
        .limit(1)
    )
    if snapshot is None:
        return None, None
    price = float(snapshot.close) if snapshot.close is not None else None
    pct = float(snapshot.pct_chg) if snapshot.pct_chg is not None else None
    return price, pct


def _is_triggered(
    alert: PriceAlert,
    price: float | None,
    pct_chg: float | None,
) -> bool:
    threshold = float(alert.threshold)
    if alert.condition == "price_above":
        return price is not None and price >= threshold
    if alert.condition == "price_below":
        return price is not None and price <= threshold
    if alert.condition == "pct_chg_above":
        return pct_chg is not None and pct_chg >= threshold
    if alert.condition == "pct_chg_below":
        return pct_chg is not None and pct_chg <= threshold
    return False


async def evaluate_alerts(db: AsyncSession) -> list[dict[str, Any]]:
    alerts = (
        await db.scalars(
            select(PriceAlert).where(
                PriceAlert.enabled.is_(True),
                PriceAlert.triggered_at.is_(None),
            )
        )
    ).all()
    if not alerts:
        return []

    triggered = []
    for alert in alerts:
        price, pct_chg = await _latest_quote(db, alert.symbol)
        alert.last_checked_at = utcnow()
        if _is_triggered(alert, price, pct_chg):
            alert.triggered_at = utcnow()
            triggered.append(
                {
                    "id": alert.id,
                    "symbol": alert.symbol,
                    "condition": alert.condition,
                    "threshold": float(alert.threshold),
                    "price": price,
                    "pct_chg": pct_chg,
                }
            )
    await db.commit()
    return triggered


def alert_to_dict(
    alert: PriceAlert, name: str | None = None
) -> dict[str, Any]:
    return {
        "id": alert.id,
        "symbol": alert.symbol,
        "name": name or alert.symbol,
        "condition": alert.condition,
        "threshold": float(alert.threshold),
        "enabled": alert.enabled,
        "triggered_at": alert.triggered_at.isoformat()
        if alert.triggered_at
        else None,
        "last_checked_at": alert.last_checked_at.isoformat()
        if alert.last_checked_at
        else None,
        "created_at": alert.created_at.isoformat(),
    }
