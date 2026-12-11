from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.db.models import (
    SavedQuery,
    Security,
    StockDailySnapshot,
    User,
    Watchlist,
    WatchlistItem,
    utcnow,
)
from app.schemas.account import (
    SavedQueryCreate,
    SavedQueryRunRequest,
    SavedQueryUpdate,
    WatchlistCreate,
    WatchlistItemAdd,
    WatchlistRename,
)
from app.services.market_data import latest_snapshot_date, query_screener_from_db

router = APIRouter(tags=["account"])


async def _get_or_create_watchlist(
    db: AsyncSession, user: User
) -> Watchlist:
    watchlist = await db.scalar(
        select(Watchlist)
        .where(Watchlist.user_id == user.id)
        .order_by(Watchlist.created_at.asc())
        .limit(1)
    )
    if watchlist is None:
        watchlist = Watchlist(user_id=user.id, name="默认分组")
        db.add(watchlist)
        await db.commit()
        await db.refresh(watchlist)
    return watchlist


async def _owned_watchlist(
    db: AsyncSession, user: User, watchlist_id: str
) -> Watchlist:
    watchlist = await db.get(Watchlist, watchlist_id)
    if watchlist is None or watchlist.user_id != user.id:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "自选分组不存在"},
        )
    return watchlist


@router.get("/watchlists")
async def list_watchlists(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    watchlist = await _get_or_create_watchlist(db, user)
    symbols = (
        await db.scalars(
            select(WatchlistItem.symbol)
            .where(WatchlistItem.watchlist_id == watchlist.id)
            .order_by(WatchlistItem.added_at.desc())
        )
    ).all()

    trade_date = await latest_snapshot_date(db)
    snapshot_map = {}
    if trade_date is not None and symbols:
        rows = (
            await db.scalars(
                select(StockDailySnapshot).where(
                    StockDailySnapshot.trade_date == trade_date,
                    StockDailySnapshot.symbol.in_(symbols),
                )
            )
        ).all()
        snapshot_map = {row.symbol: row for row in rows}

    items = []
    for symbol in symbols:
        row = snapshot_map.get(symbol)
        items.append(
            {
                "symbol": symbol,
                "name": row.name if row else symbol,
                "latest_price": float(row.close) if row and row.close else None,
                "pct_chg": float(row.pct_chg) if row and row.pct_chg is not None else None,
                "trade_date": trade_date.isoformat() if trade_date else None,
            }
        )

    return {
        "items": [
            {
                "id": watchlist.id,
                "name": watchlist.name,
                "items": items,
            }
        ]
    }


@router.post("/watchlists")
async def create_watchlist(
    payload: WatchlistCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    watchlist = Watchlist(user_id=user.id, name=payload.name)
    db.add(watchlist)
    await db.commit()
    await db.refresh(watchlist)
    return {"id": watchlist.id, "name": watchlist.name}


@router.patch("/watchlists/{watchlist_id}")
async def rename_watchlist(
    watchlist_id: str,
    payload: WatchlistRename,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    watchlist = await _owned_watchlist(db, user, watchlist_id)
    watchlist.name = payload.name
    await db.commit()
    return {"id": watchlist.id, "name": watchlist.name}


@router.post("/watchlists/{watchlist_id}/items")
async def add_watchlist_item(
    watchlist_id: str,
    payload: WatchlistItemAdd,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    watchlist = await _owned_watchlist(db, user, watchlist_id)
    symbol = payload.symbol.strip().upper()
    security = await db.get(Security, symbol)
    if security is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "未找到该证券"},
        )

    existing = await db.get(WatchlistItem, (watchlist.id, symbol))
    if existing is not None:
        return {"ok": True, "duplicate": True, "symbol": symbol}

    db.add(WatchlistItem(watchlist_id=watchlist.id, symbol=symbol))
    await db.commit()
    return {"ok": True, "duplicate": False, "symbol": symbol}


@router.delete("/watchlists/{watchlist_id}/items/{symbol}")
async def remove_watchlist_item(
    watchlist_id: str,
    symbol: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    watchlist = await _owned_watchlist(db, user, watchlist_id)
    item = await db.get(WatchlistItem, (watchlist.id, symbol.upper()))
    if item is not None:
        await db.delete(item)
        await db.commit()
    return {"ok": True}


@router.get("/saved-queries")
async def list_saved_queries(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    items = (
        await db.scalars(
            select(SavedQuery)
            .where(SavedQuery.user_id == user.id)
            .order_by(SavedQuery.created_at.desc())
        )
    ).all()
    return {
        "items": [
            {
                "id": item.id,
                "name": item.name,
                "created_at": item.created_at.isoformat(),
                "last_run_at": item.last_run_at.isoformat()
                if item.last_run_at
                else None,
                "dsl": item.dsl,
            }
            for item in items
        ]
    }


async def _owned_saved_query(
    db: AsyncSession, user: User, query_id: str
) -> SavedQuery:
    item = await db.get(SavedQuery, query_id)
    if item is None or item.user_id != user.id:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "保存问句不存在"},
        )
    return item


@router.post("/saved-queries")
async def create_saved_query(
    payload: SavedQueryCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = SavedQuery(
        user_id=user.id,
        name=payload.name,
        dsl=payload.dsl,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return {"id": item.id, "name": item.name}


@router.patch("/saved-queries/{query_id}")
async def update_saved_query(
    query_id: str,
    payload: SavedQueryUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = await _owned_saved_query(db, user, query_id)
    if payload.name is not None:
        item.name = payload.name
    if payload.dsl is not None:
        item.dsl = payload.dsl
    await db.commit()
    return {"id": item.id, "name": item.name}


@router.delete("/saved-queries/{query_id}")
async def delete_saved_query(
    query_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = await _owned_saved_query(db, user, query_id)
    await db.delete(item)
    await db.commit()
    return {"ok": True}


@router.post("/saved-queries/{query_id}/run")
async def run_saved_query(
    query_id: str,
    payload: SavedQueryRunRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = await _owned_saved_query(db, user, query_id)
    result = await query_screener_from_db(
        db,
        item.dsl,
        page=payload.page,
        page_size=payload.page_size,
    )
    if result is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "数据库暂无可用快照"},
        )
    item.last_run_at = utcnow()
    await db.commit()
    return {"id": item.id, "name": item.name, **result}
