from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
from app.services.ops import get_data_health
from app.services.plan_cache import plan_cache

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(db: AsyncSession = Depends(get_db)) -> dict:
    database = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        database = "error"

    return {
        "status": "ok" if database == "ok" else "degraded",
        "app_env": settings.app_env,
        "database": database,
        "llm_model": settings.llm_model,
        "llm_configured": bool(settings.llm_api_key),
        "plan_cache": plan_cache.stats(),
    }


@router.get("/health/data")
async def data_health(db: AsyncSession = Depends(get_db)) -> dict:
    return await get_data_health(db)


@router.get("/health/ready")
async def ready(
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict:
    database = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        database = "error"
    health = await get_data_health(db) if database == "ok" else None
    status = "ok" if database == "ok" and health and health["status"] != "error" else "degraded"
    if status != "ok":
        response.status_code = 503
    return {
        "status": status,
        "database": database,
        "data_status": health["status"] if health else None,
    }
