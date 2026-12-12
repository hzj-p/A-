from datetime import date
from decimal import Decimal

from sqlalchemy import delete

from app.db.models import (
    BlockTrade,
    ConvertibleBondSnapshot,
    DividendPlan,
    DragonTigerDetail,
    EtfSnapshot,
    FinancialReport,
    IndustryFundFlow,
    MarginDetail,
    NorthboundFlow,
    NorthboundHolding,
    PledgeSnapshot,
    ReitSnapshot,
    Security,
    ShareholderCount,
    StockDailySnapshot,
    UnlockEvent,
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
        db.add(
            DragonTigerDetail(
                symbol=SYMBOLS[0],
                trade_date=CAPITAL_DAY,
                name="测试证券1",
                close=Decimal("20.00"),
                pct_chg=Decimal("5.00"),
                turnover_rate=Decimal("8.00"),
                buy_amount=Decimal(3000000),
                sell_amount=Decimal(2000000),
                net_amount=Decimal(1000000),
                deal_amount=Decimal(5000000),
                explanation="测试上榜原因",
                source="test",
            )
        )
        db.add(
            BlockTrade(
                trade_key="test-block-trade",
                symbol=SYMBOLS[0],
                trade_date=CAPITAL_DAY,
                name="测试证券1",
                deal_price=Decimal("19.50"),
                premium_ratio=Decimal("-0.025"),
                deal_volume=100000,
                deal_amount=Decimal(1950000),
                close=Decimal("20.00"),
                pct_chg=Decimal("1.00"),
                buyer_name="测试买方",
                seller_name="测试卖方",
                source="test",
            )
        )
        db.add(
            DividendPlan(
                symbol=SYMBOLS[0],
                report_period=CAPITAL_DAY,
                plan_notice_date=CAPITAL_DAY,
                name="测试证券1",
                pretax_bonus_per10=Decimal("10.00"),
                dividend_yield=Decimal("2.50"),
                progress="实施分配",
                plan_profile="10派10.00元(含税)",
                source="test",
            )
        )
        db.add(
            UnlockEvent(
                event_key="test-unlock-event",
                symbol=SYMBOLS[0],
                free_date=date(2099, 2, 15),
                name="测试证券1",
                batch_holder_num=2,
                free_shares=1000000,
                lift_market_cap=Decimal(20000000),
                free_ratio=Decimal("5.00"),
                total_shares_ratio=Decimal("5.00"),
                free_shares_type="测试解禁",
                source="test",
            )
        )
        db.add(
            PledgeSnapshot(
                symbol=SYMBOLS[0],
                trade_date=CAPITAL_DAY,
                name="测试证券1",
                pledge_ratio=Decimal("12.50"),
                pledge_market_cap=Decimal(30000000),
                repurchase_balance=Decimal(25000000),
                pledge_deal_num=3,
                industry=INDUSTRY,
                source="test",
            )
        )
        db.add(
            EtfSnapshot(
                symbol="999301.SH",
                trade_date=CAPITAL_DAY,
                name="测试ETF",
                price=Decimal("1.234"),
                pct_chg=Decimal("1.20"),
                volume=1000000,
                amount=Decimal(1234000),
                turnover_rate=Decimal("2.00"),
                total_mv=Decimal(100000000),
                fund_type="股票型",
                source="test",
            )
        )
        db.add(
            ReitSnapshot(
                symbol="999302.SH",
                trade_date=CAPITAL_DAY,
                name="测试REIT",
                price=Decimal("5.00"),
                pct_chg=Decimal("-0.50"),
                volume=200000,
                amount=Decimal(1000000),
                fund_scale=Decimal(2000000000),
                asset_type="产业园",
                exchange="SH",
                source="test",
            )
        )
        db.add(
            ConvertibleBondSnapshot(
                symbol="999303.SH",
                trade_date=CAPITAL_DAY,
                name="测试转债",
                price=Decimal("120.00"),
                pct_chg=Decimal("0.80"),
                volume=300000,
                amount=Decimal(3600000),
                conversion_price=Decimal("10.00"),
                conversion_premium_ratio=Decimal("12.50"),
                underlying_symbol=SYMBOLS[0],
                underlying_name="测试证券1",
                rating="AA",
                issue_scale=Decimal(500000000),
                expire_date=date(2030, 1, 1),
                source="test",
            )
        )
        db.add(
            FinancialReport(
                symbol=SYMBOLS[0],
                report_period=CAPITAL_DAY,
                report_type="Q3",
                revision_no=1,
                announce_date=CAPITAL_DAY,
                revenue=Decimal(100000000),
                net_profit=Decimal(20000000),
                roe=Decimal("12.00"),
                revenue_yoy=Decimal("8.00"),
                net_profit_yoy=Decimal("10.00"),
                source="test",
            )
        )
        db.add(
            IndustryFundFlow(
                trade_date=CAPITAL_DAY,
                category="test_industry",
                flow_type="broad",
                name="测试行业",
                avg_pct_chg=Decimal("1.20"),
                in_amount=Decimal(3000000),
                out_amount=Decimal(2000000),
                net_amount=Decimal(1000000),
                net_ratio=Decimal("5.00"),
                leader_symbol=SYMBOLS[0],
                leader_name="测试证券1",
                leader_pct_chg=Decimal("3.00"),
                source="test",
            )
        )
        db.add(
            ShareholderCount(
                symbol=SYMBOLS[0],
                end_date=CAPITAL_DAY,
                name="测试证券1",
                holder_num=10000,
                prev_holder_num=12000,
                holder_num_change=-2000,
                holder_num_ratio=Decimal("-16.67"),
                avg_market_cap=Decimal(200000),
                notice_date=CAPITAL_DAY,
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
        await db.execute(
            delete(DragonTigerDetail).where(
                DragonTigerDetail.trade_date == CAPITAL_DAY
            )
        )
        await db.execute(
            delete(BlockTrade).where(BlockTrade.trade_date == CAPITAL_DAY)
        )
        await db.execute(
            delete(ShareholderCount).where(
                ShareholderCount.symbol.in_(SYMBOLS)
            )
        )
        await db.execute(
            delete(DividendPlan).where(DividendPlan.symbol.in_(SYMBOLS))
        )
        await db.execute(
            delete(UnlockEvent).where(UnlockEvent.symbol.in_(SYMBOLS))
        )
        await db.execute(
            delete(PledgeSnapshot).where(
                PledgeSnapshot.symbol.in_(SYMBOLS)
            )
        )
        await db.execute(
            delete(EtfSnapshot).where(EtfSnapshot.symbol == "999301.SH")
        )
        await db.execute(
            delete(ReitSnapshot).where(ReitSnapshot.symbol == "999302.SH")
        )
        await db.execute(
            delete(ConvertibleBondSnapshot).where(
                ConvertibleBondSnapshot.symbol == "999303.SH"
            )
        )
        await db.execute(
            delete(IndustryFundFlow).where(
                IndustryFundFlow.trade_date == CAPITAL_DAY
            )
        )
        await db.execute(
            delete(FinancialReport).where(
                FinancialReport.symbol.in_(SYMBOLS)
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
        assert body["shareholder"]["holder_num"] == 10000
        assert body["dragon_tiger"][0]["net_amount"] == 1000000.0
        assert body["block_trades"][0]["premium_ratio"] == -2.5

        dragon = await client.get("/api/market/dragon-tiger")
        assert dragon.status_code == 200
        assert dragon.json()["rows"][0]["explanation"] == "测试上榜原因"
        blocks = await client.get("/api/market/block-trades")
        assert blocks.status_code == 200
        assert blocks.json()["rows"][0]["deal_amount"] == 1950000.0
        holders = await client.get("/api/market/shareholders")
        assert holders.status_code == 200
        assert holders.json()["items"][0]["holder_num"] == 10000

        assert body["dividends"][0]["dividend_yield"] == 2.5
        assert body["unlocks"][0]["total_shares_ratio"] == 5.0
        assert body["pledge"]["pledge_ratio"] == 12.5

        dividends = await client.get("/api/market/dividends")
        assert dividends.status_code == 200
        assert dividends.json()["rows"][0]["symbol"] == "999101.SH"
        pledges = await client.get("/api/market/pledges")
        assert pledges.status_code == 200
        assert pledges.json()["rows"][0]["pledge_ratio"] == 12.5

        etfs = await client.get("/api/market/etfs?limit=5")
        assert etfs.status_code == 200
        assert etfs.json()["count"] >= 1
        assert etfs.json()["rows"][0]["symbol"] == "999301.SH"
        reits = await client.get("/api/market/reits?limit=5")
        assert reits.status_code == 200
        assert reits.json()["rows"][0]["asset_type"] == "产业园"
        bonds = await client.get("/api/market/convertible-bonds?limit=5")
        assert bonds.status_code == 200
        assert bonds.json()["rows"][0]["underlying_symbol"] == "999101.SH"
        flow = await client.get("/api/market/industry-fund-flow?limit=5")
        assert flow.status_code == 200
        assert flow.json()["rows"][0]["net_amount"] == 1000000.0
        assert flow.json()["net_inflow_total"] == 1000000.0

        history = await client.get("/api/stocks/999101.SH/financials/history")
        assert history.status_code == 200
        assert history.json()["rows"][0]["roe"] == 12.0
        detail = await client.get("/api/instruments/999301.SH")
        assert detail.status_code == 200
        assert detail.json()["kind"] == "etf"
        bond_detail = await client.get("/api/instruments/999303.SH")
        assert bond_detail.status_code == 200
        assert bond_detail.json()["underlying_symbol"] == "999101.SH"
    finally:
        await _cleanup()
