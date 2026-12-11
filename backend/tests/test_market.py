import pytest


@pytest.mark.asyncio
async def test_rankings_sorted_and_st_excluded(client):
    response = await client.get("/api/market/rankings?mode=eod&limit=5")
    assert response.status_code == 200
    body = response.json()
    rows = body["rows"]
    assert len(rows) == 5
    assert all(not row["is_st"] for row in rows)
    values = [row["pct_chg"] for row in rows]
    assert values == sorted(values, reverse=True)


@pytest.mark.asyncio
async def test_rankings_include_st_when_requested(client):
    response = await client.get(
        "/api/market/rankings?mode=intraday&limit=50&exclude_st=false"
    )
    assert response.status_code == 200
    rows = response.json()["rows"]
    assert any(row["is_st"] for row in rows)


@pytest.mark.asyncio
async def test_market_overview(client):
    response = await client.get("/api/market/overview")
    assert response.status_code == 200
    body = response.json()
    assert len(body["indices"]) >= 3
    assert body["breadth"]["total"] > 0
