from datetime import date
from decimal import Decimal

from sqlalchemy import delete

from app.db.models import Security, StockDailySnapshot
from app.db.session import SessionLocal

DAY = date(2099, 2, 2)
SYMBOLS = ("999101.SH", "999102.SH")
INDUSTRY = "测试行业"


async def _seed() -> None:
    async with SessionLocal() as db:
        for index, symbol in enumerate(SYMBOLS):
            db.add(
                Security(
                    symbol=symbol,
                    code=symbol.split(".")[0],
                    name=f"测试证券{index + 1}",
                    market="SH",
                    board="主板",
                    industry=INDUSTRY,
                    industry_detail=f"{INDUSTRY}-测试子行业",
                    main_business="测试主营业务",
                    province="测试省",
                    status="listed",
                    is_st=False,
                )
            )
            db.add(
                StockDailySnapshot(
                    trade_date=DAY,
                    symbol=symbol,
                    snapshot_id="test-research",
                    market="SH",
                    board="主板",
                    industry=INDUSTRY,
                    name=f"测试证券{index + 1}",
                    trade_status="trading",
                    is_st=False,
                    price_date=DAY,
                    close=Decimal("20.00") + index,
                    pct_chg=Decimal("1.00") + index,
                    amount=Decimal(1000000),
                    total_mv=Decimal(100000000) - index,
                    pe_ttm=Decimal("15.00"),
                    pb=Decimal("2.00"),
                    roe=Decimal("12.00"),
                    ret_5d=Decimal("3.00"),
                    ret_20d=Decimal("8.00"),
                    ret_60d=Decimal("15.00"),
                    amplitude=Decimal("4.00"),
                    volume_ratio=Decimal("1.50"),
                    high_120d=Decimal("25.00"),
                    low_120d=Decimal("15.00"),
                    avg_amount_20d=Decimal(800000),
                    missing_fields=[],
                    source="test",
                )
            )
        await db.commit()


async def _cleanup() -> None:
    async with SessionLocal() as db:
        await db.execute(
            delete(StockDailySnapshot).where(
                StockDailySnapshot.trade_date == DAY
            )
        )
        await db.execute(delete(Security).where(Security.symbol.in_(SYMBOLS)))
        await db.commit()


async def test_industry_overview_and_stock_profile(client):
    await _seed()
    try:
        industries = await client.get("/api/market/industries")
        assert industries.status_code == 200
        items = industries.json()["items"]
        target = next(item for item in items if item["industry"] == INDUSTRY)
        assert target["count"] == 2
        assert target["advances"] == 2

        response = await client.get("/api/stocks/999101.SH/profile")
        assert response.status_code == 200
        body = response.json()
        assert body["industry"] == INDUSTRY
        assert body["industry_detail"] == f"{INDUSTRY}-测试子行业"
        assert body["main_business"] == "测试主营业务"
        assert body["ret_60d"] == 15.0
        assert body["volume_ratio"] == 1.5
        assert len(body["industry_peers"]) == 1
        assert body["industry_peers"][0]["symbol"] == "999102.SH"
        assert body["financials"]["roe"] == 12.0
    finally:
        await _cleanup()
