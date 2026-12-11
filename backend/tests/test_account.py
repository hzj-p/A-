import pytest

from app.db.models import Security
from app.db.session import SessionLocal


async def _seed_security() -> None:
    async with SessionLocal() as db:
        if await db.get(Security, "600519.SH") is None:
            db.add(
                Security(
                    symbol="600519.SH",
                    code="600519",
                    name="贵州茅台",
                    market="SH",
                    board="主板",
                    status="listed",
                    is_st=False,
                )
            )
            await db.commit()


@pytest.mark.asyncio
async def test_watchlist_flow(client):
    await _seed_security()
    login = await client.post(
        "/api/auth/login",
        json={"phone": "13800000010", "code": "123456"},
    )
    assert login.status_code == 200

    watchlists = await client.get("/api/watchlists")
    assert watchlists.status_code == 200
    watchlist_id = watchlists.json()["items"][0]["id"]

    added = await client.post(
        f"/api/watchlists/{watchlist_id}/items",
        json={"symbol": "600519.SH"},
    )
    assert added.status_code == 200
    assert added.json()["symbol"] == "600519.SH"

    listed = await client.get("/api/watchlists")
    assert listed.status_code == 200
    items = listed.json()["items"][0]["items"]
    assert any(item["symbol"] == "600519.SH" for item in items)

    removed = await client.delete(
        f"/api/watchlists/{watchlist_id}/items/600519.SH"
    )
    assert removed.status_code == 200


@pytest.mark.asyncio
async def test_saved_query_flow(client):
    login = await client.post(
        "/api/auth/login",
        json={"phone": "13800000011", "code": "123456"},
    )
    assert login.status_code == 200

    created = await client.post(
        "/api/saved-queries",
        json={
            "name": "PE 0-20",
            "dsl": {
                "filters": [
                    {"field": "is_st", "op": "eq", "value": False},
                    {"field": "pe_ttm", "op": "between", "value": [0, 20]},
                ],
                "sort": [{"field": "total_mv", "direction": "desc"}],
                "limit": 20,
            },
        },
    )
    assert created.status_code == 200
    query_id = created.json()["id"]

    listed = await client.get("/api/saved-queries")
    assert listed.status_code == 200
    assert any(item["id"] == query_id for item in listed.json()["items"])

    removed = await client.delete(f"/api/saved-queries/{query_id}")
    assert removed.status_code == 200
