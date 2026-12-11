from datetime import date

import pytest
from sqlalchemy import delete

from app.db.models import StockDailySnapshot
from app.db.session import SessionLocal


async def _seed_snapshot() -> None:
    async with SessionLocal() as db:
        key = (date(2026, 12, 10), "600519.SH")
        if await db.get(StockDailySnapshot, key) is None:
            db.add(
                StockDailySnapshot(
                    trade_date=date(2026, 12, 10),
                    symbol="600519.SH",
                    snapshot_id="test-snapshot",
                    market="SH",
                    board="主板",
                    name="贵州茅台",
                    trade_status="trading",
                    is_st=False,
                    price_date=date(2026, 12, 10),
                    close=1520,
                    pct_chg=1.2,
                    ret_5d=2.0,
                    ret_20d=3.0,
                    amount=4_000_000_000,
                    total_mv=1_900_000_000_000,
                    circ_mv=1_900_000_000_000,
                    turnover_rate=0.5,
                    pe_ttm=20,
                    pb=7,
                    roe=24,
                    revenue_yoy=10,
                    net_profit_yoy=12,
                    missing_fields=[],
                    source="test",
                )
            )
            await db.commit()


@pytest.mark.asyncio
async def test_export_csv(client):
    await _seed_snapshot()
    try:
        response = await client.post(
            "/api/screener/export",
            json={
                "dsl": {
                    "filters": [
                        {"field": "is_st", "op": "eq", "value": False}
                    ],
                    "sort": [{"field": "total_mv", "direction": "desc"}],
                }
            },
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        assert response.headers["x-export-rows"] == "1"

        text = response.content.decode("utf-8-sig")
        assert "代码,名称" in text
        assert "600519" in text
        assert "贵州茅台" in text
        assert ",否," in text
    finally:
        async with SessionLocal() as db:
            await db.execute(
                delete(StockDailySnapshot).where(
                    StockDailySnapshot.trade_date == date(2026, 12, 10),
                    StockDailySnapshot.symbol == "600519.SH",
                )
            )
            await db.commit()
