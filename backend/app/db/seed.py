from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Plan

PLANS: list[dict] = [
    {
        "code": "free",
        "name": "免费版",
        "daily_credits": 50,
        "monthly_credits": 1000,
        "max_tokens_per_request": 1024,
        "allowed_models": ["deepseek-flash"],
        "price_cents": 0,
    },
    {
        "code": "basic",
        "name": "基础版",
        "daily_credits": 300,
        "monthly_credits": 6000,
        "max_tokens_per_request": 2048,
        "allowed_models": ["deepseek-flash"],
        "price_cents": 1900,
    },
    {
        "code": "pro",
        "name": "专业版",
        "daily_credits": 1000,
        "monthly_credits": 20000,
        "max_tokens_per_request": 4096,
        "allowed_models": ["deepseek-flash", "deepseek-v4-pro"],
        "price_cents": 9900,
    },
]


async def seed_plans(db: AsyncSession) -> None:
    existing = await db.scalar(select(Plan.code).limit(1))
    if existing:
        return
    for item in PLANS:
        db.add(Plan(**item))
    await db.commit()
