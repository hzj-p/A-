from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.db.models import PriceAlert, Security, User, utcnow
from app.schemas.alert import AlertCreate, AlertUpdate
from app.services.alerts import alert_to_dict

router = APIRouter(prefix="/alerts", tags=["alerts"])


async def _owned(
    db: AsyncSession, user: User, alert_id: str
) -> PriceAlert:
    alert = await db.get(PriceAlert, alert_id)
    if alert is None or alert.user_id != user.id:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "提醒不存在"},
        )
    return alert


@router.get("")
async def list_alerts(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(
            select(PriceAlert, Security.name)
            .outerjoin(Security, Security.symbol == PriceAlert.symbol)
            .where(PriceAlert.user_id == user.id)
            .order_by(PriceAlert.created_at.desc())
        )
    ).all()
    return {
        "items": [
            alert_to_dict(alert, name) for alert, name in rows
        ]
    }


@router.post("")
async def create_alert(
    payload: AlertCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    symbol = payload.symbol.strip().upper()
    security = await db.get(Security, symbol)
    if security is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "未找到该证券"},
        )
    alert = PriceAlert(
        user_id=user.id,
        symbol=symbol,
        condition=payload.condition,
        threshold=payload.threshold,
    )
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return alert_to_dict(alert, security.name)


@router.patch("/{alert_id}")
async def update_alert(
    alert_id: str,
    payload: AlertUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    alert = await _owned(db, user, alert_id)
    if payload.enabled is not None:
        alert.enabled = payload.enabled
        if payload.enabled:
            alert.triggered_at = None
    if payload.threshold is not None:
        alert.threshold = payload.threshold
        alert.triggered_at = None
    alert.last_checked_at = utcnow()
    await db.commit()
    security = await db.get(Security, alert.symbol)
    return alert_to_dict(alert, security.name if security else None)


@router.delete("/{alert_id}")
async def delete_alert(
    alert_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    alert = await _owned(db, user, alert_id)
    await db.delete(alert)
    await db.commit()
    return {"ok": True}
