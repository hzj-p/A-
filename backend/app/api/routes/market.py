from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
from app.services.market_data import (
    get_data_status,
    get_market_overview_from_db,
    get_rankings_from_db,
)
from app.services.ranking import get_market_overview, get_rankings

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/overview")
async def overview(db: AsyncSession = Depends(get_db)) -> dict:
    stored = await get_market_overview_from_db(db)
    if stored is not None:
        return stored
    return get_market_overview()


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
