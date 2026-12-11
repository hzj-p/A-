from datetime import date, datetime, timezone

import pytest
from sqlalchemy import delete

from app.db.models import (
    IntradaySnapshot,
    PriceAlert,
    Security,
)
from app.db.session import SessionLocal
from app.services.alerts import evaluate_alerts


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
async def test_alert_crud_and_trigger(client):
    await _seed_security()
    login = await client.post(
        "/api/auth/login",
        json={"phone": "13800000013", "code": "123456"},
    )
    assert login.status_code == 200

    created = await client.post(
        "/api/alerts",
        json={
            "symbol": "600519.SH",
            "condition": "price_above",
            "threshold": 100,
        },
    )
    assert created.status_code == 200
    alert_id = created.json()["id"]

    listed = await client.get("/api/alerts")
    assert listed.status_code == 200
    assert any(item["id"] == alert_id for item in listed.json()["items"])

    paused = await client.patch(
        f"/api/alerts/{alert_id}", json={"enabled": False}
    )
    assert paused.status_code == 200
    assert paused.json()["enabled"] is False

    enabled = await client.patch(
        f"/api/alerts/{alert_id}", json={"enabled": True}
    )
    assert enabled.status_code == 200
    assert enabled.json()["enabled"] is True

    async with SessionLocal() as db:
        db.add(
            IntradaySnapshot(
                trade_date=date(2026, 12, 10),
                symbol="600519.SH",
                price_time=datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
                latest_price=150,
                pre_close=140,
                pct_chg=7.14,
                quote_level="minute",
                source="test",
            )
        )
        await db.commit()

    async with SessionLocal() as db:
        triggered = await evaluate_alerts(db)
    assert any(item["id"] == alert_id for item in triggered)

    after = await client.get("/api/alerts")
    assert after.status_code == 200
    row = next(item for item in after.json()["items"] if item["id"] == alert_id)
    assert row["triggered_at"] is not None

    async with SessionLocal() as db:
        await db.execute(delete(PriceAlert).where(PriceAlert.id == alert_id))
        await db.execute(
            delete(IntradaySnapshot).where(
                IntradaySnapshot.symbol == "600519.SH",
                IntradaySnapshot.trade_date == date(2026, 12, 10),
            )
        )
        await db.commit()
