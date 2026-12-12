from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.cache import cached_json
from app.services.market_data import search_announcements_from_db

router = APIRouter(prefix="/announcements", tags=["announcements"])


@router.get("/search")
async def search(
    q: str | None = Query(default=None),
    symbol: str | None = Query(default=None),
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> dict:
    key = (
        f"announcements:{q or ''}:{symbol or ''}:{start or ''}:"
        f"{end or ''}:{page}:{page_size}"
    )
    return await cached_json(
        key,
        30,
        lambda: search_announcements_from_db(
            db,
            keyword=q,
            symbol=symbol,
            start=start,
            end=end,
            page=page,
            page_size=page_size,
        ),
    )
