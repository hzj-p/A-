from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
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
