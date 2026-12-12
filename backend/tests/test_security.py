import pytest

from app.core.config import settings


@pytest.mark.asyncio
async def test_cookie_csrf_required(client):
    settings.csrf_enabled = True
    try:
        login = await client.post(
            "/api/auth/login",
            json={"phone": "13800000099", "code": "123456"},
        )
        assert login.status_code == 200
        csrf = client.cookies.get("csrf_token")
        assert csrf

        blocked = await client.post("/api/sessions", json={"title": "csrf"})
        assert blocked.status_code == 403
        assert blocked.json()["detail"]["code"] == "csrf_failed"

        allowed = await client.post(
            "/api/sessions",
            json={"title": "csrf"},
            headers={"X-CSRF-Token": csrf},
        )
        assert allowed.status_code == 200
    finally:
        settings.csrf_enabled = False
