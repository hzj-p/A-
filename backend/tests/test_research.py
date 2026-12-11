from datetime import date
from decimal import Decimal

from sqlalchemy import delete

from app.db.models import (
    MarginDetail,
    NorthboundFlow,
    NorthboundHolding,
    Security,
    StockDailySnapshot,
)
from app.db.session import SessionLocal

DAY = date(2099, 2, 2)
CAPITAL_DAY = date(2099, 2, 1)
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
        db.add(
            MarginDetail(
                symbol=SYMBOLS[0],
                trade_date=CAPITAL_DAY,
                market_name="融资融券_沪市",
                name="测试证券1",
                financing_balance=Decimal(5000000),
                securities_balance=Decimal(200000),
                total_balance=Decimal(5200000),
                financing_net_buy=Decimal(300000),
                source="test",
            )
        )
        db.add(
            NorthboundHolding(
                symbol=SYMBOLS[0],
                trade_date=CAPITAL_DAY,
                name="测试证券1",
                hold_shares=100000,
                hold_market_cap=Decimal(2000000),
                hold_shares_ratio=Decimal("3.50"),
                free_shares_ratio=Decimal("3.60"),
                source="test",
            )
        )
        db.add_all(
            [
                NorthboundFlow(
                    trade_date=CAPITAL_DAY,
                    mutual_type="005",
                    name="北向合计",
                    turnover_amount=Decimal(300000000000),
                    source="test",
                ),
                NorthboundFlow(
                    trade_date=CAPITAL_DAY,
                    mutual_type="006",
                    name="南向合计",
                    net_buy_amount=Decimal(8000000000),
                    source="test",
                ),
            ]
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
        await db.execute(
            delete(MarginDetail).where(MarginDetail.trade_date == CAPITAL_DAY)
        )
        await db.execute(
            delete(NorthboundHolding).where(
                NorthboundHolding.trade_date == CAPITAL_DAY
            )
        )
        await db.execute(
            delete(NorthboundFlow).where(
                NorthboundFlow.trade_date == CAPITAL_DAY
            )
        )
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
        assert body["margin"]["financing_balance"] == 5000000.0
        assert body["northbound"]["hold_shares_ratio"] == 3.5

        capital = await client.get("/api/market/capital")
        assert capital.status_code == 200
        capital_body = capital.json()
        assert capital_body["northbound"]["turnover"] == 300000000000.0
        assert capital_body["margin"]["financing_balance"] == 5000000.0
        assert (
            capital_body["top_margin_net_buy"][0]["symbol"] == "999101.SH"
        )
    finally:
        await _cleanup()
