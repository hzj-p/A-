import pytest


@pytest.mark.asyncio
async def test_rename_session(client):
    login = await client.post(
        "/api/auth/login",
        json={"phone": "13800000012", "code": "123456"},
    )
    assert login.status_code == 200

    created = await client.post(
        "/api/sessions",
        json={"title": "原始标题"},
    )
    assert created.status_code == 200
    session_id = created.json()["session_id"]

    renamed = await client.patch(
        f"/api/sessions/{session_id}",
        json={"title": "新标题"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "新标题"

    listed = await client.get("/api/sessions")
    assert listed.status_code == 200
    assert any(
        item["session_id"] == session_id and item["title"] == "新标题"
        for item in listed.json()["items"]
    )

    deleted = await client.delete(f"/api/sessions/{session_id}")
    assert deleted.status_code == 200
