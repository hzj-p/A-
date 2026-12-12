from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.cache import cached_json
from app.core.config import settings
from app.services.market_data import (
    get_block_trades_from_db,
    get_capital_overview_from_db,
    get_convertible_bonds_from_db,
    get_data_status,
    get_dividends_from_db,
    get_dragon_tiger_from_db,
    get_etfs_from_db,
    get_industry_fund_flow_from_db,
    get_industry_overview_from_db,
    get_market_overview_from_db,
    get_pledges_from_db,
    get_rankings_from_db,
    get_reits_from_db,
    get_sector_overview_from_db,
    get_shareholders_from_db,
    get_unlocks_from_db,
)
from app.services.ranking import get_market_overview, get_rankings

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/overview")
async def overview(db: AsyncSession = Depends(get_db)) -> dict:
    async def load() -> dict:
        stored = await get_market_overview_from_db(db)
        return stored if stored is not None else get_market_overview()

    return await cached_json("market:overview", 20, load)


@router.get("/sectors")
async def sectors(db: AsyncSession = Depends(get_db)) -> dict:
    payload = await cached_json(
        "market:sectors", 30, lambda: get_sector_overview_from_db(db)
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "数据库暂无可用快照"},
        )
    return payload


@router.get("/industries")
async def industries(db: AsyncSession = Depends(get_db)) -> dict:
    payload = await cached_json(
        "market:industries", 30, lambda: get_industry_overview_from_db(db)
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "数据库暂无可用快照"},
        )
    return payload


@router.get("/industry-fund-flow")
async def industry_fund_flow(
    flow_type: str = Query(default="broad", pattern="^(broad|detail)$"),
    limit: int = Query(default=60, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:industry-flow:{flow_type}:{limit}",
        30,
        lambda: get_industry_fund_flow_from_db(
            db, flow_type=flow_type, limit=limit
        ),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "行业资金流尚未同步"},
        )
    return payload


@router.get("/capital")
async def capital(db: AsyncSession = Depends(get_db)) -> dict:
    payload = await cached_json(
        "market:capital", 30, lambda: get_capital_overview_from_db(db)
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "资金面数据尚未同步"},
        )
    return payload


@router.get("/dragon-tiger")
async def dragon_tiger(
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:dragon-tiger:{limit}",
        30,
        lambda: get_dragon_tiger_from_db(db, limit=limit),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "龙虎榜数据尚未同步"},
        )
    return payload


@router.get("/block-trades")
async def block_trades(
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:block-trades:{limit}",
        30,
        lambda: get_block_trades_from_db(db, limit=limit),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "大宗交易数据尚未同步"},
        )
    return payload


@router.get("/shareholders")
async def shareholders(
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:shareholders:{limit}",
        60,
        lambda: get_shareholders_from_db(db, limit=limit),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "股东户数尚未同步"},
        )
    return payload


@router.get("/dividends")
async def dividends(
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:dividends:{limit}",
        120,
        lambda: get_dividends_from_db(db, limit=limit),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "分红数据尚未同步"},
        )
    return payload


@router.get("/unlocks")
async def unlocks(
    days: int = Query(default=90, ge=1, le=730),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:unlocks:{days}:{limit}",
        300,
        lambda: get_unlocks_from_db(db, days=days, limit=limit),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "解禁数据尚未同步"},
        )
    return payload


@router.get("/pledges")
async def pledges(
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:pledges:{limit}",
        120,
        lambda: get_pledges_from_db(db, limit=limit),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "质押数据尚未同步"},
        )
    return payload


@router.get("/etfs")
async def etfs(
    limit: int = Query(default=50, ge=1, le=200),
    fund_type: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:etfs:{limit}:{fund_type or 'all'}",
        30,
        lambda: get_etfs_from_db(db, limit=limit, fund_type=fund_type),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "ETF 数据尚未同步"},
        )
    return payload


@router.get("/reits")
async def reits(
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:reits:{limit}",
        30,
        lambda: get_reits_from_db(db, limit=limit),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "REITs 数据尚未同步"},
        )
    return payload


@router.get("/convertible-bonds")
async def convertible_bonds(
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await cached_json(
        f"market:convertible-bonds:{limit}",
        30,
        lambda: get_convertible_bonds_from_db(db, limit=limit),
    )
    if payload is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "可转债数据尚未同步"},
        )
    return payload


@router.get("/data-status")
async def data_status(db: AsyncSession = Depends(get_db)) -> dict:
    return await get_data_status(db)


@router.get("/rankings")
async def rankings(
    metric: str = Query(default="pct_chg"),
    mode: str = Query(default="eod", pattern="^(eod|intraday)$"),
    limit: int = Query(default=20, ge=1, le=100),
    exclude_st: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict:
    effective_limit = min(limit, settings.ranking_max_limit)
    effective_exclude_st = (
        settings.ranking_default_exclude_st if exclude_st is None else exclude_st
    )

    async def load() -> dict:
        payload = await get_rankings_from_db(
            db,
            metric=metric,
            mode=mode,
            limit=effective_limit,
            exclude_st=effective_exclude_st,
        )
        if payload is not None:
            return payload
        return get_rankings(
            metric=metric,
            mode=mode,
            limit=effective_limit,
            exclude_st=effective_exclude_st,
        )

    key = (
        f"market:rankings:{metric}:{mode}:{effective_limit}:"
        f"{int(effective_exclude_st)}"
    )
    return await cached_json(key, 15, load)
