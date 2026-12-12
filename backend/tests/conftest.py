import os
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test.db")
os.environ.setdefault("JWT_SECRET", "test-secret-key-at-least-32-bytes-long!!")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("CSRF_ENABLED", "false")
os.environ.setdefault("CACHE_ENABLED", "false")
# 测试不调用外部 LLM，强制走规则兜底
os.environ["LLM_API_KEY"] = ""

TEST_DB = Path("test.db")
if TEST_DB.exists():
    TEST_DB.unlink()

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.seed import seed_plans
from app.db.session import SessionLocal, init_db
from app.main import app


@pytest_asyncio.fixture(autouse=True)
async def prepare_db():
    await init_db()
    async with SessionLocal() as db:
        await seed_plans(db)
    yield


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
