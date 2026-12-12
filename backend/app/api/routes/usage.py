from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.db.models import UsageLedger, User
from app.services.quota import get_usage_summary

router = APIRouter(prefix="/usage", tags=["usage"])


@router.get("/summary")
async def summary(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await get_usage_summary(db, user)


@router.get("/ledger")
async def ledger(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.scalars(
            select(UsageLedger)
            .where(UsageLedger.user_id == user.id)
            .order_by(UsageLedger.id.desc())
            .limit(limit)
        )
    ).all()
    return {
        "items": [
            {
                "id": row.id,
                "trace_id": row.trace_id,
                "model": row.model,
                "tokens_in": row.tokens_in,
                "tokens_out": row.tokens_out,
                "credits": float(row.credits),
                "cost_usd": float(row.cost_usd),
                "status": row.status,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }
