from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.routes import (
    account,
    alerts,
    announcements,
    auth,
    chat,
    health,
    instruments,
    market,
    screener,
    stocks,
    usage,
)
from app.core.config import settings
from app.core.csrf import CSRFMiddleware
from app.core.middleware import SecurityHeadersMiddleware
from app.core.rate_limit import RateLimitMiddleware
from app.db.seed import seed_plans
from app.db.session import SessionLocal, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with SessionLocal() as db:
        await seed_plans(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="A股研究助手后端骨架：登录、额度、榜单、筛选、个股、对话（SSE）",
    lifespan=lifespan,
)

app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=settings.trusted_host_list
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(CSRFMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

for module in (
    health,
    auth,
    chat,
    instruments,
    market,
    screener,
    stocks,
    usage,
    account,
    alerts,
    announcements,
):
    app.include_router(module.router, prefix=settings.api_prefix)


@app.get("/")
async def root() -> dict:
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "docs": "/docs",
        "health": f"{settings.api_prefix}/health",
    }
