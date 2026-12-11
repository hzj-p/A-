"""行业资金流：新浪行业板块资金净流入（公开接口，原型用）。

同时保存两套口径：
- broad：约 48 个传统行业板块；
- detail：约 150 个细分行业板块。
"""

from __future__ import annotations

import argparse
import asyncio
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import IndustryFundFlow
from app.db.session import SessionLocal, init_db
from app.etl.capital import _dec, _dedupe
from app.etl.minute_poll import now_china
from app.etl.sina import _to_symbol
from app.etl.upsert import upsert_rows

SINA_FLOW_URL = (
    "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
    "MoneyFlow.ssl_bkzj_bk"
)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://finance.sina.com.cn/",
}
FLOW_TYPES = {"broad": 0, "detail": 2}


async def fetch_flow_type(
    client: httpx.AsyncClient, fenlei: int
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for page in range(1, 6):
        response = await client.get(
            SINA_FLOW_URL,
            params={
                "page": page,
                "num": 100,
                "sort": "netamount",
                "asc": 0,
                "fenlei": fenlei,
            },
            headers=HEADERS,
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, list) or not data:
            break
        items.extend(data)
        if len(data) < 100:
            break
    return items


def _symbol(value: str | None) -> str | None:
    if not value:
        return None
    mapped = _to_symbol(value)
    return mapped[0] if mapped else value


async def sync_industry_flow(db: AsyncSession) -> dict[str, Any]:
    trade_date = now_china().date()
    payload: list[dict[str, Any]] = []

    async with httpx.AsyncClient(
        timeout=30, follow_redirects=True, headers=HEADERS
    ) as client:
        for flow_type, fenlei in FLOW_TYPES.items():
            items = await fetch_flow_type(client, fenlei)
            for item in items:
                category = str(item.get("category") or "").strip()
                name = str(item.get("name") or "").strip()
                if not category or not name:
                    continue
                avg_pct = _dec(item.get("avg_changeratio"))
                net_ratio = _dec(item.get("ratioamount"))
                leader_pct = _dec(item.get("ts_changeratio"))
                leader_ratio = _dec(item.get("ts_ratioamount"))
                payload.append(
                    {
                        "trade_date": trade_date,
                        "category": category,
                        "flow_type": flow_type,
                        "name": name,
                        "avg_pct_chg": avg_pct * 100
                        if avg_pct is not None
                        else None,
                        "in_amount": _dec(item.get("inamount")),
                        "out_amount": _dec(item.get("outamount")),
                        "net_amount": _dec(item.get("netamount")),
                        "net_ratio": net_ratio * 100
                        if net_ratio is not None
                        else None,
                        "turnover": _dec(item.get("turnover")),
                        "leader_symbol": _symbol(item.get("ts_symbol")),
                        "leader_name": item.get("ts_name"),
                        "leader_pct_chg": leader_pct * 100
                        if leader_pct is not None
                        else None,
                        "leader_net_ratio": leader_ratio * 100
                        if leader_ratio is not None
                        else None,
                        "source": "sina",
                    }
                )

    count = await upsert_rows(
        db,
        IndustryFundFlow,
        _dedupe(payload, ("trade_date", "category", "flow_type")),
        ["trade_date", "category", "flow_type"],
    )
    return {"date": trade_date.isoformat(), "rows": count}


async def main() -> None:
    parser = argparse.ArgumentParser(description="同步行业资金流")
    parser.parse_args()
    await init_db()
    async with SessionLocal() as db:
        print(await sync_industry_flow(db))


if __name__ == "__main__":
    asyncio.run(main())
