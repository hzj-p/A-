import pytest


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["database"] == "ok"
    assert body["llm_model"] == "deepseek-flash"


@pytest.mark.asyncio
async def test_data_health(client):
    response = await client.get("/api/health/data")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ok", "warning", "error"}
    assert isinstance(body["datasets"], list)
    assert len(body["datasets"]) > 0
    assert "jobs" in body


@pytest.mark.asyncio
async def test_metrics(client):
    response = await client.get("/api/metrics")
    assert response.status_code == 200
    assert "astock_up 1" in response.text
    assert "astock_data_health_status" in response.text
