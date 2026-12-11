from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Plan, UsageLedger, User, UserQuota, utcnow

CHINA_TZ = timezone(timedelta(hours=8))


def china_today() -> date:
    return datetime.now(CHINA_TZ).date()


def next_month_start(day: date) -> date:
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


async def _ensure_plan(db: AsyncSession) -> Plan:
    plan = await db.get(Plan, settings.default_plan)
    if plan is None:
        plan = Plan(
            code=settings.default_plan,
            name="免费版",
            daily_credits=50,
            monthly_credits=1000,
            max_tokens_per_request=settings.chat_max_tokens,
            allowed_models=[settings.llm_model],
            price_cents=0,
        )
        db.add(plan)
        await db.flush()
    return plan


async def get_or_create_quota(db: AsyncSession, user: User) -> UserQuota:
    quota = await db.get(UserQuota, user.id)
    today = china_today()

    if quota is None:
        plan = await _ensure_plan(db)
        quota = UserQuota(
            user_id=user.id,
            plan_code=plan.code,
            daily_used=0,
            monthly_used=0,
            daily_reset_on=today,
            monthly_reset_on=next_month_start(today),
        )
        db.add(quota)
        await db.commit()
        await db.refresh(quota)
        return quota

    changed = False
    if quota.daily_reset_on != today:
        quota.daily_used = 0
        quota.daily_reset_on = today
        changed = True
    if quota.monthly_reset_on <= today:
        quota.monthly_used = 0
        quota.monthly_reset_on = next_month_start(today)
        changed = True
    if changed:
        quota.updated_at = utcnow()
        await db.commit()
        await db.refresh(quota)
    return quota


def _check_plan_limit(plan: Plan, quota: UserQuota, credits: int) -> None:
    if quota.daily_used + credits > plan.daily_credits:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "quota_exceeded",
                "message": "今日积分已用完",
                "daily_credits": plan.daily_credits,
                "daily_used": quota.daily_used,
            },
        )
    if (
        plan.monthly_credits is not None
        and quota.monthly_used + credits > plan.monthly_credits
    ):
        raise HTTPException(
            status_code=429,
            detail={
                "code": "quota_exceeded",
                "message": "本月积分已用完",
                "monthly_credits": plan.monthly_credits,
                "monthly_used": quota.monthly_used,
            },
        )


async def reserve_credits(
    db: AsyncSession,
    user: User,
    credits: int = 1,
    trace_id: str = "",
) -> UserQuota:
    quota = await get_or_create_quota(db, user)
    plan = await db.get(Plan, quota.plan_code)
    if plan is None:
        raise HTTPException(
            status_code=500,
            detail={"code": "internal_error", "message": "套餐配置缺失"},
        )

    _check_plan_limit(plan, quota, credits)

    quota.daily_used += credits
    quota.monthly_used += credits
    quota.updated_at = utcnow()
    db.add(
        UsageLedger(
            user_id=user.id,
            plan_code=quota.plan_code,
            trace_id=trace_id,
            model=settings.llm_model,
            credits=Decimal(credits),
            cost_usd=Decimal(0),
            status="reserved",
        )
    )
    await db.commit()
    await db.refresh(quota)
    return quota


async def settle_credits(
    db: AsyncSession,
    user_id: str,
    trace_id: str,
    tokens_in: int = 0,
    tokens_out: int = 0,
    cached_tokens: int = 0,
    cost_usd: float | Decimal = 0,
) -> None:
    ledger = await db.scalar(
        select(UsageLedger).where(
            UsageLedger.user_id == user_id,
            UsageLedger.trace_id == trace_id,
            UsageLedger.status == "reserved",
        )
    )
    if ledger is None:
        return
    ledger.tokens_in = tokens_in
    ledger.tokens_out = tokens_out
    ledger.cached_tokens = cached_tokens
    ledger.cost_usd = Decimal(str(cost_usd))
    ledger.status = "settled"
    await db.commit()


async def release_credits(db: AsyncSession, user_id: str, trace_id: str) -> None:
    ledger = await db.scalar(
        select(UsageLedger).where(
            UsageLedger.user_id == user_id,
            UsageLedger.trace_id == trace_id,
            UsageLedger.status == "reserved",
        )
    )
    if ledger is None:
        return
    quota = await db.get(UserQuota, user_id)
    if quota is not None:
        quota.daily_used = max(0, quota.daily_used - int(ledger.credits))
        quota.monthly_used = max(0, quota.monthly_used - int(ledger.credits))
        quota.updated_at = utcnow()
    ledger.status = "released"
    await db.commit()


async def get_usage_summary(db: AsyncSession, user: User) -> dict:
    quota = await get_or_create_quota(db, user)
    plan = await db.get(Plan, quota.plan_code)
    if plan is None:
        raise HTTPException(
            status_code=500,
            detail={"code": "internal_error", "message": "套餐配置缺失"},
        )

    daily_remaining = max(0, plan.daily_credits - quota.daily_used)
    monthly_remaining = (
        None
        if plan.monthly_credits is None
        else max(0, plan.monthly_credits - quota.monthly_used)
    )
    return {
        "plan": {
            "code": plan.code,
            "name": plan.name,
            "daily_credits": plan.daily_credits,
            "monthly_credits": plan.monthly_credits,
            "allowed_models": plan.allowed_models,
        },
        "daily_used": quota.daily_used,
        "daily_remaining": daily_remaining,
        "monthly_used": quota.monthly_used,
        "monthly_remaining": monthly_remaining,
        "daily_reset_on": quota.daily_reset_on.isoformat(),
        "monthly_reset_on": quota.monthly_reset_on.isoformat(),
    }
