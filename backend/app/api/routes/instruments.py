from decimal import Decimal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.cache import cached_json
from app.etl.sina import fetch_kline, symbol_to_sina
from app.services.market_data import get_instrument_from_db

router = APIRouter(prefix="/instruments", tags=["instruments"])


def _bar_row(bar: dict) -> dict | None:
    try:
        close = Decimal(str(bar.get("close")))
        volume = Decimal(str(bar.get("volume") or 0))
    except (ArithmeticError, TypeError, ValueError):
        return None
    return {
        "date": bar.get("day"),
        "open": float(bar.get("open") or close),
        "high": float(bar.get("high") or close),
        "low": float(bar.get("low") or close),
        "close": float(close),
        "volume": int(volume),
        "amount": float(close * volume),
    }


@router.get("/{symbol}")
async def detail(
    symbol: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = await cached_json(
        f"instrument:detail:{symbol.upper()}",
        30,
        lambda: get_instrument_from_db(db, symbol),
    )
    if item is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "未找到该交易品种"},
        )
    return item


@router.get("/{symbol}/kline")
async def kline(
    symbol: str,
    days: int = Query(default=120, ge=20, le=500),
) -> dict:
    async with httpx.AsyncClient(timeout=25, follow_redirects=True) as client:
        bars = await fetch_kline(client, symbol_to_sina(symbol), days=days)
    if not bars:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "该品种暂无 K 线数据"},
        )

    rows = [row for bar in bars if (row := _bar_row(bar)) is not None]
    if not rows:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "该品种暂无 K 线数据"},
        )
    return {
        "symbol": symbol.upper(),
        "period": "1d",
        "adjust": "none",
        "trade_date": rows[-1]["date"],
        "source": "sina",
        "bars": rows,
    }
