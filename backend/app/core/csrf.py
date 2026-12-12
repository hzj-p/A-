"""Cookie 登录的 CSRF 防护：双提交 Cookie + 请求头校验。"""

from __future__ import annotations

import hmac
import secrets

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
EXEMPT_PATHS = {
    f"{settings.api_prefix}/auth/login",
    f"{settings.api_prefix}/health",
}


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def set_csrf_cookie(response, token: str) -> None:
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=token,
        httponly=False,
        samesite="lax",
        secure=not settings.is_dev,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


class CSRFMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if (
            not settings.csrf_enabled
            or request.method in SAFE_METHODS
            or request.url.path in EXEMPT_PATHS
        ):
            return await call_next(request)

        # Bearer Token 客户端不依赖 Cookie，不需要 CSRF。
        if request.headers.get("authorization", "").lower().startswith("bearer "):
            return await call_next(request)

        if not request.cookies.get("access_token"):
            return await call_next(request)

        cookie_token = request.cookies.get(settings.csrf_cookie_name, "")
        header_token = request.headers.get(settings.csrf_header_name, "")
        if not cookie_token or not header_token or not hmac.compare_digest(
            cookie_token, header_token
        ):
            return JSONResponse(
                status_code=403,
                content={
                    "detail": {
                        "code": "csrf_failed",
                        "message": "安全校验失败，请刷新页面后重试",
                    }
                },
            )
        return await call_next(request)
