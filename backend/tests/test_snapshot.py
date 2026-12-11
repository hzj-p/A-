from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import delete

from app.db.models import IntradaySnapshot, StockDailySnapshot
from app.db.session import SessionLocal
from app.etl.snapshot import refresh_snapshot_intraday

DAY = date(2099, 1, 2)
SYMBOL = "999001.SH"


async def test_refresh_snapshot_intraday_updates_price_fields():
    async with SessionLocal() as db:
        db.add(
            StockDailySnapshot(
                trade_date=DAY,
                symbol=SYMBOL,
                snapshot_id="test-snapshot",
                market="SH",
                board="主板",
                name="测试证券",
                trade_status="trading",
                is_st=False,
                price_date=DAY,
                close=Decimal("10.00"),
                pct_chg=Decimal("1.00"),
                amount=Decimal(1000000),
                missing_fields=[],
                source="test",
            )
        )
        db.add(
            IntradaySnapshot(
                trade_date=DAY,
                symbol=SYMBOL,
                price_time=datetime.now(UTC),
                latest_price=Decimal("11.00"),
                pre_close=Decimal("9.90"),
                pct_chg=Decimal("11.11"),
                volume=100,
                amount=Decimal(2000000),
                quote_level="minute",
                source="test",
            )
        )
        await db.commit()

    try:
        async with SessionLocal() as db:
            count = await refresh_snapshot_intraday(db, DAY)
            assert count == 1

        async with SessionLocal() as db:
            row = await db.get(StockDailySnapshot, (DAY, SYMBOL))
            assert row is not None
            assert row.close == Decimal("11.0000")
            assert row.pct_chg == Decimal("11.1100")
            assert row.amount == Decimal("2000000.00")
            assert row.price_date == DAY
    finally:
        async with SessionLocal() as db:
            await db.execute(
                delete(StockDailySnapshot).where(
                    StockDailySnapshot.trade_date == DAY,
                    StockDailySnapshot.symbol == SYMBOL,
                )
            )
            await db.execute(
                delete(IntradaySnapshot).where(
                    IntradaySnapshot.trade_date == DAY,
                    IntradaySnapshot.symbol == SYMBOL,
                )
            )
            await db.commit()
