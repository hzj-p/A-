import pytest


@pytest.mark.asyncio
async def test_login_me_and_logout(client):
    response = await client.post(
        "/api/auth/login",
        json={"phone": "13800000001", "code": "123456"},
    )
    assert response.status_code == 200
    assert response.json()["phone"] == "13800000001"

    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["phone"] == "13800000001"
    assert me.json()["usage"]["plan"]["code"] == "free"

    logout = await client.post("/api/auth/logout")
    assert logout.status_code == 200


@pytest.mark.asyncio
async def test_chat_requires_login(client):
    response = await client.post(
        "/api/chat",
        json={"message": "今日涨幅最多的股票"},
    )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "unauthenticated"


@pytest.mark.asyncio
async def test_chat_after_login(client):
    login = await client.post(
        "/api/auth/login",
        json={"phone": "13800000002", "code": "123456"},
    )
    assert login.status_code == 200

    response = await client.post(
        "/api/chat",
        json={"message": "今日涨幅最多的股票"},
    )
    assert response.status_code == 200
    body = response.text
    assert "event: plan" in body
    assert "event: block" in body
    assert "event: done" in body
