from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.cache import cached_json
from app.etl.minute import fetch_and_store_minute
from app.etl.sina import fetch_and_store_kline
from app.mock_data import MOCK_ANNOUNCEMENTS, MOCK_TRADE_DATE
from app.services.market_data import (
    compare_stocks_from_db,
    get_announcements_from_db,
    get_financial_history_from_db,
    get_financials_from_db,
    get_kline_from_db,
    get_minute_kline_from_db,
    get_stock_from_db,
    get_stock_profile_from_db,
)
from app.services.ranking import find_stock, search_stocks

router = APIRouter(prefix="/stocks", tags=["stocks"])


@router.get("/search")
async def search(q: str = Query(default=""), limit: int = Query(default=10, ge=1, le=20)) -> dict:
    return {"items": search_stocks(q, limit)}


@router.get("/compare")
async def compare(
    symbols: str = Query(..., description="逗号分隔，2–6 只"),
    days: int = Query(default=120, ge=20, le=500),
    adjust: str = Query(default="qfq", pattern="^(none|qfq|hfq)$"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    items = [item.strip() for item in symbols.split(",") if item.strip()]
    if len(items) < 2 or len(items) > 6:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_query",
                "message": "请选择 2–6 只证券进行对比",
            },
        )
    payload = await compare_stocks_from_db(
        db,
        symbols=items,
        days=days,
        adjust=adjust,
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "missing_data",
                "message": "所选证券历史数据不足，无法对比",
            },
        )
    return payload


@router.get("/{symbol}")
async def detail(
    symbol: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    stored = await get_stock_from_db(db, symbol)
    if stored is not None:
        return stored

    stock = find_stock(symbol)
    if stock is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "未找到该证券"},
        )
    return {
        **stock,
        "trade_date": MOCK_TRADE_DATE,
        "financials": {
            "report_period": "2026-09-30",
            "roe": stock.get("roe"),
            "revenue_yoy": stock.get("revenue_yoy"),
            "net_profit_yoy": stock.get("net_profit_yoy"),
        },
    }


@router.get("/{symbol}/profile")
async def profile(
    symbol: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    stored = await cached_json(
        f"stock:profile:{symbol.upper()}",
        15,
        lambda: get_stock_profile_from_db(db, symbol),
    )
    if stored is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "未找到该证券"},
        )
    return stored


@router.get("/{symbol}/kline")
async def kline(
    symbol: str,
    period: str = Query(default="1d", pattern="^(1d|1m)$"),
    adjust: str = Query(default="none", pattern="^(none|qfq|hfq)$"),
    limit: int = Query(default=60, ge=1, le=2000),
    refresh: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if period == "1m":
        minute_limit = max(240, min(limit, 1200))
        minute_bars = await get_minute_kline_from_db(
            db, symbol, limit=minute_limit
        )
        if len(minute_bars) < 2 or refresh:
            try:
                await fetch_and_store_minute(db, symbol, days=5)
                minute_bars = await get_minute_kline_from_db(
                    db, symbol, limit=minute_limit
                )
            except Exception:
                minute_bars = []
        if not minute_bars:
            raise HTTPException(
                status_code=404,
                detail={"code": "no_match", "message": "分钟数据暂不可用"},
            )
        return {
            "symbol": symbol.upper(),
            "period": "1m",
            "adjust": "none",
            "trade_date": minute_bars[-1]["date"][:10],
            "source": f"database/{minute_bars[-1]['source']}",
            "bars": minute_bars,
        }

    stored_bars = await get_kline_from_db(db, symbol, limit=limit, adjust=adjust)
    if len(stored_bars) < 2:
        # 全市场快照只有最新一条；历史不足 2 条时按需拉取一次
        try:
            await fetch_and_store_kline(db, symbol, days=max(limit, 120))
            stored_bars = await get_kline_from_db(
                db, symbol, limit=limit, adjust=adjust
            )
        except Exception:
            stored_bars = []

    if stored_bars:
        return {
            "symbol": symbol.upper(),
            "period": period,
            "adjust": adjust,
            "trade_date": stored_bars[-1]["date"],
            "source": "database",
            "bars": stored_bars,
        }

    stock = find_stock(symbol)
    if stock is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "未找到该证券"},
        )

    base = float(stock["latest_price"])
    today = date(2026, 12, 10)
    bars = []
    for index in range(limit):
        day = today - timedelta(days=limit - index - 1)
        close = round(base * (0.92 + 0.16 * index / max(1, limit - 1)), 2)
        bars.append(
            {
                "date": day.isoformat(),
                "open": round(close * 0.996, 2),
                "high": round(close * 1.012, 2),
                "low": round(close * 0.986, 2),
                "close": close,
                "volume": 1_000_000 + index * 10_000,
                "amount": round(close * (1_000_000 + index * 10_000), 2),
            }
        )

    return {
        "symbol": stock["symbol"],
        "period": period,
        "adjust": adjust,
        "trade_date": MOCK_TRADE_DATE,
        "source": "mock",
        "bars": bars,
    }


@router.get("/{symbol}/financials")
async def financials(
    symbol: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    stored = await get_financials_from_db(db, symbol)
    if stored is not None:
        return stored

    stock = find_stock(symbol)
    if stock is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "未找到该证券"},
        )
    return {
        "symbol": stock["symbol"],
        "report_period": "2026-09-30",
        "announce_date": "2026-10-28",
        "roe": stock.get("roe"),
        "revenue_yoy": stock.get("revenue_yoy"),
        "net_profit_yoy": stock.get("net_profit_yoy"),
        "pe_ttm": stock.get("pe_ttm"),
        "pb": stock.get("pb"),
    }


@router.get("/{symbol}/financials/history")
async def financial_history(
    symbol: str,
    periods: int = Query(default=8, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stored = await cached_json(
        f"stock:financials-history:{symbol.upper()}:{periods}",
        300,
        lambda: get_financial_history_from_db(
            db, symbol, periods=periods
        ),
    )
    if stored is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "暂无财务历史数据"},
        )
    return stored


@router.get("/{symbol}/announcements")
async def announcements(
    symbol: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    stored = await get_announcements_from_db(db, symbol)
    if stored:
        return {"symbol": symbol.upper(), "items": stored}

    stock = find_stock(symbol)
    if stock is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "未找到该证券"},
        )
    items = [item for item in MOCK_ANNOUNCEMENTS if item["symbol"] == stock["symbol"]]
    return {"symbol": stock["symbol"], "items": items}
