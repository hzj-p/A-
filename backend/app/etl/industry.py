"""行业与公司画像同步：东方财富数据中心（原型用）。

一次分页拉取全市场公司基本信息，按证券代码匹配本地证券表，
补充一级行业、三级行业、主营介绍和省份，不进新证券。
"""

from __future__ import annotations

import argparse
import asyncio
from typing import Any

import httpx
from sqlalchemy import bindparam, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Security, StockDailySnapshot
from app.db.session import SessionLocal, init_db
from app.etl.snapshot import build_snapshot_for_date

EASTMONEY_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://data.eastmoney.com/",
}
COLUMNS = "SECUCODE,EM2016,BOARD_NAME_1LEVEL,MAIN_BUSINESS,PROVINCE"


async def fetch_company_profiles(
    page_size: int = 500,
) -> dict[str, dict[str, Any]]:
    profiles: dict[str, dict[str, Any]] = {}
    page = 1
    pages = 1

    async with httpx.AsyncClient(
        timeout=40, follow_redirects=True, headers=HEADERS
    ) as client:
        while page <= pages:
            response = await client.get(
                EASTMONEY_URL,
                params={
                    "reportName": "RPT_F10_ORG_BASICINFO",
                    "columns": COLUMNS,
                    "pageNumber": page,
                    "pageSize": page_size,
                    "sortTypes": 1,
                    "sortColumns": "SECUCODE",
                    "source": "WEB",
                    "client": "WEB",
                },
            )
            response.raise_for_status()
            body = response.json()
            result = body.get("result") or {}
            pages = int(result.get("pages") or 1)
            data = result.get("data") or []
            if not data:
                break

            for item in data:
                symbol = str(item.get("SECUCODE") or "").upper()
                if not symbol:
                    continue
                profiles[symbol] = {
                    "industry": item.get("BOARD_NAME_1LEVEL"),
                    "industry_detail": item.get("EM2016"),
                    "main_business": item.get("MAIN_BUSINESS"),
                    "province": item.get("PROVINCE"),
                }

            print(
                f"  公司画像第 {page}/{pages} 页，累计 {len(profiles)} 条"
            )
            page += 1
            await asyncio.sleep(0.15)

    return profiles


async def sync_industry_profile(
    db: AsyncSession,
    rebuild_snapshot: bool = True,
) -> dict[str, int]:
    profiles = await fetch_company_profiles()
    symbols = set((await db.scalars(select(Security.symbol))).all())
    matched = {
        symbol: item for symbol, item in profiles.items() if symbol in symbols
    }
    if not matched:
        return {"profiles": 0, "snapshot": 0}

    table = Security.__table__
    statement = (
        table.update()
        .where(table.c.symbol == bindparam("b_symbol"))
        .values(
            industry=bindparam("v_industry"),
            industry_detail=bindparam("v_detail"),
            main_business=bindparam("v_business"),
            province=bindparam("v_province"),
        )
    )
    params = [
        {
            "b_symbol": symbol,
            "v_industry": item["industry"],
            "v_detail": item["industry_detail"],
            "v_business": item["main_business"],
            "v_province": item["province"],
        }
        for symbol, item in matched.items()
    ]
    await db.execute(statement, params)
    await db.commit()

    snapshot_count = 0
    if rebuild_snapshot:
        latest = await db.scalar(select(func.max(StockDailySnapshot.trade_date)))
        if latest is not None:
            snapshot_count = await build_snapshot_for_date(
                db, latest, snapshot_source="sina"
            )

    return {"profiles": len(matched), "snapshot": snapshot_count}


async def main() -> None:
    parser = argparse.ArgumentParser(description="同步行业与公司画像")
    parser.add_argument("--no-rebuild", action="store_true")
    args = parser.parse_args()

    await init_db()
    async with SessionLocal() as db:
        result = await sync_industry_profile(
            db, rebuild_snapshot=not args.no_rebuild
        )
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
