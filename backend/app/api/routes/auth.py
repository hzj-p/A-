import re

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.csrf import generate_csrf_token, set_csrf_cookie
from app.core.security import create_access_token
from app.db.models import User, utcnow
from app.schemas.auth import LoginRequest, UserResponse
from app.services.quota import get_or_create_quota, get_usage_summary

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=UserResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    if not re.fullmatch(r"1\d{10}", payload.phone):
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_phone", "message": "请输入 11 位手机号"},
        )

    if settings.is_dev:
        if payload.code != "123456":
            raise HTTPException(
                status_code=401,
                detail={
                    "code": "invalid_code",
                    "message": "开发环境验证码固定为 123456",
                },
            )
    else:
        raise HTTPException(
            status_code=501,
            detail={
                "code": "sms_not_configured",
                "message": "短信登录尚未接入，请配置短信服务商",
            },
        )

    user = await db.scalar(select(User).where(User.phone == payload.phone))
    if user is None:
        user = User(phone=payload.phone)
        db.add(user)
        await db.flush()

    user.last_login_at = utcnow()
    await db.commit()
    await get_or_create_quota(db, user)

    token = create_access_token(user.id)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=not settings.is_dev,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    set_csrf_cookie(response, generate_csrf_token())
    return UserResponse(user_id=user.id, phone=user.phone)


@router.post("/logout")
async def logout(response: Response) -> dict:
    response.delete_cookie("access_token", path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    return {"ok": True}


@router.get("/me")
async def me(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    usage = await get_usage_summary(db, user)
    return {
        "user_id": user.id,
        "phone": user.phone,
        "usage": usage,
    }
