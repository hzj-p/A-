import time

from fastapi import APIRouter, Depends, Response
from fastapi.responses import PlainTextResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.cache import cache_stats
from app.core.config import settings
from app.services.ops import get_data_health
from app.services.plan_cache import plan_cache

router = APIRouter(tags=["health"])
_metrics_cache: tuple[float, str] | None = None
_METRICS_TTL = 30


def _label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _render_metrics(health: dict) -> str:
    status_code = (
        0
        if health["status"] == "ok"
        else 1
        if health["status"] == "warning"
        else 2
    )
    lines = [
        "# HELP astock_up A股研究助手进程存活",
        "# TYPE astock_up gauge",
        "astock_up 1",
        "# HELP astock_data_health_status 数据健康状态：ok=0 warning=1 error=2",
        "# TYPE astock_data_health_status gauge",
        f"astock_data_health_status {status_code}",
    ]
    for item in health["datasets"]:
        labels = f'dataset="{_label(item["key"])}"'
        lines.extend(
            [
                f"astock_dataset_rows{{{labels}}} {item['rows']}",
                f"astock_dataset_age_days{{{labels}}} {item['age_days'] if item['age_days'] is not None else -1}",
            ]
        )
    return "\n".join(lines) + "\n"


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
        "api_cache": cache_stats(),
    }


@router.get("/health/data")
async def data_health(db: AsyncSession = Depends(get_db)) -> dict:
    return await get_data_health(db)


@router.get("/metrics", response_class=PlainTextResponse)
async def metrics(db: AsyncSession = Depends(get_db)) -> PlainTextResponse:
    global _metrics_cache
    now = time.monotonic()
    if _metrics_cache is not None and now - _metrics_cache[0] < _METRICS_TTL:
        return PlainTextResponse(_metrics_cache[1])
    health = await get_data_health(db)
    payload = _render_metrics(health)
    _metrics_cache = (now, payload)
    return PlainTextResponse(payload)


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
