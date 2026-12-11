"""ETF、公募 REITs、可转债行情与要素（公开接口，原型用）。

- ETF：新浪基金节点，约 1,400 只；
- REITs：上交所代码 JS + 深交所产品列表 API 取代码，新浪批量报价；
- 可转债：东方财富可转债列表取发行要素，新浪批量报价，按正股价格计算转股溢价。
"""

from __future__ import annotations

import argparse
import asyncio
import re
from datetime import date
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ConvertibleBondSnapshot,
    EtfSnapshot,
    ReitSnapshot,
    Security,
    StockDailySnapshot,
)
from app.db.session import SessionLocal, init_db
from app.etl.capital import HEADERS as EM_HEADERS
from app.etl.capital import _date, _dec, _get_page, _int
from app.etl.minute_poll import now_china
from app.etl.sina import (
    HEADERS as SINA_HEADERS,
)
from app.etl.sina import _to_symbol, fetch_bulk_quotes
from app.etl.upsert import upsert_rows

SINA_NODE_URL = (
    "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
    "Market_Center.getHQNodeData"
)
SSE_REIT_URL = "https://www.sse.com.cn/js/common/ssesuggestreitsdata.js"
SZSE_REIT_URL = "https://www.szse.cn/api/report/ShowReport/data"


async def fetch_sina_node(
    client: httpx.AsyncClient, node: str, limit: int = 3000
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page = 1
    while len(items) < limit:
        data = None
        for attempt in range(3):
            try:
                response = await client.get(
                    SINA_NODE_URL,
                    params={
                        "page": page,
                        "num": 100,
                        "sort": "mktcap",
                        "asc": 0,
                        "node": node,
                    },
                    headers=SINA_HEADERS,
                )
                response.raise_for_status()
                data = response.json()
                break
            except (httpx.HTTPError, ValueError):
                if attempt == 2:
                    raise
                await asyncio.sleep(1 + attempt)
        if not data:
            break
        items.extend(data)
        if len(data) < 100:
            break
        page += 1
        await asyncio.sleep(0.15)
    return items[:limit]


def _infer_fund_type(name: str) -> str:
    upper = name.upper()
    if any(key in upper for key in ("货币", "现金", "日利", "添益")):
        return "货币型"
    if any(
        key in upper
        for key in (
            "债",
            "国债",
            "信用",
            "转债",
            "短融",
            "融资",
            "政金",
            "利率",
        )
    ):
        return "债券型"
    if any(key in upper for key in ("黄金", "白银", "商品")):
        return "商品型"
    if any(
        key in upper
        for key in ("QDII", "纳指", "标普", "恒生", "港股", "海外", "中概")
    ):
        return "跨境型"
    if any(
        key in upper
        for key in (
            "ETF",
            "指数",
            "300",
            "500",
            "1000",
            "创业板",
            "科创",
            "沪深",
            "中证",
            "上证",
            "深证",
            "红利",
            "医药",
            "消费",
            "军工",
            "光伏",
            "新能源",
            "芯片",
            "半导体",
            "证券",
        )
    ):
        return "股票型"
    return "其他"


def _infer_reit_type(name: str) -> str:
    if any(key in name for key in ("产业园", "产园", "工业园")):
        return "产业园"
    if any(key in name for key in ("仓储", "物流")):
        return "仓储物流"
    if "高速" in name:
        return "高速公路"
    if any(key in name for key in ("能源", "光伏", "风电", "水电", "水务")):
        return "能源环保"
    if any(key in name for key in ("安居", "租赁", "住房", "保租")):
        return "保障性租赁住房"
    if any(key in name for key in ("消费", "奥莱", "商业")):
        return "消费基础设施"
    if any(key in name for key in ("数据中心", "科技")):
        return "数据中心"
    return "其他"


async def sync_etfs(db: AsyncSession) -> dict[str, Any]:
    async with httpx.AsyncClient(
        timeout=40, follow_redirects=True, headers=SINA_HEADERS
    ) as client:
        items = await fetch_sina_node(client, "etf_hq_fund")
        trade_date = now_china().date()

    payload = []
    for item in items:
        mapped = _to_symbol(str(item.get("symbol") or ""))
        price = _dec(item.get("trade"))
        if mapped is None or price is None or price <= 0:
            continue
        symbol, _, _ = mapped
        total_mv = _dec(item.get("mktcap"))
        payload.append(
            {
                "symbol": symbol,
                "trade_date": trade_date,
                "name": str(item.get("name") or symbol),
                "price": price,
                "pct_chg": _dec(item.get("changepercent")),
                "volume": _int(item.get("volume")),
                "amount": _dec(item.get("amount")),
                "turnover_rate": _dec(item.get("turnoverratio")),
                "total_mv": total_mv * 10000
                if total_mv is not None
                else None,
                "fund_type": _infer_fund_type(str(item.get("name") or "")),
                "source": "sina",
            }
        )

    count = await upsert_rows(
        db, EtfSnapshot, payload, ["symbol"]
    )
    return {"rows": count, "date": trade_date.isoformat()}


async def fetch_reit_codes(
    client: httpx.AsyncClient,
) -> tuple[list[str], dict[str, Decimal]]:
    codes: set[str] = set()
    scales: dict[str, Decimal] = {}

    try:
        response = await client.get(
            SSE_REIT_URL,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.sse.com.cn/"},
        )
        response.raise_for_status()
        text = response.content.decode("gbk", errors="ignore")
        codes.update(re.findall(r'val:"(\d{6})"', text))
    except httpx.HTTPError:
        pass

    try:
        for page in range(1, 4):
            response = await client.get(
                SZSE_REIT_URL,
                params={
                    "SHOWTYPE": "JSON",
                    "CATALOGID": "scsj_cpml_jj_jcssjjlb",
                    "PAGENO": page,
                },
                headers={
                    "User-Agent": "Mozilla/5.0",
                    "Referer": "https://www.szse.cn/market/product/list/reits/index.html",
                },
            )
            response.raise_for_status()
            body = response.json()
            data = body[0].get("data") if body else []
            if not data:
                break
            for row in data:
                match = re.search(r"code=(\d{6})", str(row.get("sys_key") or ""))
                if match is None:
                    continue
                code = match.group(1)
                codes.add(code)
                scale = str(row.get("dqgm") or "").replace(",", "")
                if scale:
                    scales[code] = Decimal(scale) * 10000
    except (httpx.HTTPError, ValueError, KeyError, IndexError):
        pass

    return sorted(codes), scales


def _reit_symbol(code: str) -> str:
    market = "SH" if code.startswith(("508", "509")) else "SZ"
    return f"{code}.{market}"


async def sync_reits(db: AsyncSession) -> dict[str, Any]:
    async with httpx.AsyncClient(
        timeout=40, follow_redirects=True, headers=SINA_HEADERS
    ) as client:
        codes, scales = await fetch_reit_codes(client)
        symbols = [_reit_symbol(code) for code in codes]
        quotes = await fetch_bulk_quotes(client, symbols, batch_size=500)
        trade_date = now_china().date()

    payload = []
    for symbol, quote in quotes.items():
        code = symbol.split(".")[0]
        price = quote.get("close")
        if price is None or price <= 0:
            continue
        payload.append(
            {
                "symbol": symbol,
                "trade_date": trade_date,
                "name": str(quote.get("name") or symbol),
                "price": price,
                "pct_chg": quote.get("pct_chg"),
                "volume": quote.get("volume"),
                "amount": quote.get("amount"),
                "fund_scale": scales.get(code),
                "asset_type": _infer_reit_type(
                    str(quote.get("name") or "")
                ),
                "exchange": symbol.split(".")[1],
                "source": "sina",
            }
        )

    count = await upsert_rows(
        db, ReitSnapshot, payload, ["symbol"]
    )
    return {"rows": count, "date": trade_date.isoformat()}


async def fetch_bond_profiles(
    client: httpx.AsyncClient,
) -> dict[str, dict[str, Any]]:
    profiles: dict[str, dict[str, Any]] = {}
    for page in range(1, 5):
        result = await _get_page(
            client,
            "RPT_BOND_CB_LIST",
            page,
            columns=(
                "SECUCODE,SECURITY_NAME_ABBR,CONVERT_STOCK_CODE,"
                "INITIAL_TRANSFER_PRICE,TRANSFER_PREMIUM_RATIO,RATING,"
                "ACTUAL_ISSUE_SCALE,EXPIRE_DATE,LISTING_DATE,DELIST_DATE"
            ),
            page_size=500,
        )
        data = result.get("data") or []
        if not data:
            break
        for item in data:
            symbol = str(item.get("SECUCODE") or "").upper()
            if symbol.endswith((".SH", ".SZ")):
                profiles[symbol] = item
    return profiles


async def sync_convertible_bonds(db: AsyncSession) -> dict[str, Any]:
    today = now_china().date()
    async with httpx.AsyncClient(
        timeout=40, follow_redirects=True, headers=EM_HEADERS
    ) as client:
        profiles = await fetch_bond_profiles(client)
        active = {
            symbol: item
            for symbol, item in profiles.items()
            if not _date(item.get("DELIST_DATE"))
            and (_date(item.get("LISTING_DATE")) or today) <= today
            and (_date(item.get("EXPIRE_DATE")) or date.max) > today
        }

    async with httpx.AsyncClient(
        timeout=40, follow_redirects=True, headers=SINA_HEADERS
    ) as client:
        quotes = await fetch_bulk_quotes(
            client, list(active), batch_size=500
        )

    stocks = (
        await db.execute(
            select(Security.code, Security.symbol, Security.name)
        )
    ).all()
    stock_by_code = {
        code: (symbol, name) for code, symbol, name in stocks
    }

    latest = await db.scalar(
        select(func.max(StockDailySnapshot.trade_date))
    )
    close_by_symbol: dict[str, Decimal] = {}
    if latest is not None:
        snapshot_rows = (
            await db.execute(
                select(StockDailySnapshot.symbol, StockDailySnapshot.close).where(
                    StockDailySnapshot.trade_date == latest
                )
            )
        ).all()
        close_by_symbol = {
            symbol: close
            for symbol, close in snapshot_rows
            if close is not None
        }

    trade_date = today
    payload = []
    for symbol, quote in quotes.items():
        profile = active.get(symbol, {})
        underlying_code = str(profile.get("CONVERT_STOCK_CODE") or "")
        underlying = stock_by_code.get(underlying_code)
        underlying_symbol = underlying[0] if underlying else None
        underlying_name = underlying[1] if underlying else None
        conversion_price = _dec(profile.get("INITIAL_TRANSFER_PRICE"))
        bond_price = quote.get("close")
        premium = _dec(profile.get("TRANSFER_PREMIUM_RATIO"))
        if premium == 100:
            premium = None
        if (
            premium is None
            and conversion_price
            and bond_price is not None
            and underlying_symbol
            and underlying_symbol in close_by_symbol
        ):
            underlying_price = close_by_symbol[underlying_symbol]
            conversion_value = (
                Decimal(100) / conversion_price * underlying_price
            )
            if conversion_value != 0:
                premium = (
                    bond_price / conversion_value - Decimal(1)
                ) * Decimal(100)

        issue_scale = _dec(profile.get("ACTUAL_ISSUE_SCALE"))
        payload.append(
            {
                "symbol": symbol,
                "trade_date": trade_date,
                "name": str(
                    profile.get("SECURITY_NAME_ABBR")
                    or quote.get("name")
                    or symbol
                ),
                "price": bond_price,
                "pct_chg": quote.get("pct_chg"),
                "volume": quote.get("volume"),
                "amount": quote.get("amount"),
                "conversion_price": conversion_price,
                "conversion_premium_ratio": premium,
                "underlying_symbol": underlying_symbol,
                "underlying_name": underlying_name,
                "rating": profile.get("RATING"),
                "issue_scale": issue_scale * 100000000
                if issue_scale is not None
                else None,
                "expire_date": _date(profile.get("EXPIRE_DATE")),
                "source": "eastmoney/sina",
            }
        )

    count = await upsert_rows(
        db, ConvertibleBondSnapshot, payload, ["symbol"]
    )
    return {"rows": count, "date": trade_date.isoformat()}


async def sync_instruments(db: AsyncSession) -> dict[str, Any]:
    return {
        "etfs": await sync_etfs(db),
        "reits": await sync_reits(db),
        "convertible_bonds": await sync_convertible_bonds(db),
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="同步 ETF、REITs、可转债")
    parser.parse_args()
    await init_db()
    async with SessionLocal() as db:
        print(await sync_instruments(db))


if __name__ == "__main__":
    asyncio.run(main())
