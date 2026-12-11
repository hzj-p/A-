import pytest


@pytest.mark.asyncio
async def test_usage_summary_and_ledger(client):
    login = await client.post(
        "/api/auth/login",
        json={"phone": "13800000003", "code": "123456"},
    )
    assert login.status_code == 200

    summary = await client.get("/api/usage/summary")
    assert summary.status_code == 200
    body = summary.json()
    assert body["plan"]["code"] == "free"
    assert body["daily_remaining"] <= body["plan"]["daily_credits"]

    chat = await client.post(
        "/api/chat",
        json={"message": "今日涨幅前 5"},
    )
    assert chat.status_code == 200

    after = await client.get("/api/usage/summary")
    assert after.status_code == 200
    assert after.json()["daily_used"] == 1

    ledger = await client.get("/api/usage/ledger")
    assert ledger.status_code == 200
    assert ledger.json()["items"]
