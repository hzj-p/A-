"""新浪财经公开接口数据源（开发/原型用）。

不依赖 token，能拿到：
- 全 A 股列表与最新快照（价格、涨跌幅、成交额、PE、PB、市值、换手率）
- 个股历史日 K（OHLCV）

正式生产仍建议使用有授权的 Tushare/Wind/iFinD；本模块用于让 P0 先跑真实数据。
"""

from __future__ import annotations

import asyncio
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    DailyBasic,
    DailyQuote,
    IndexQuote,
    IntradaySnapshot,
    Security,
)
from app.etl.snapshot import build_snapshot_for_date
from app.etl.upsert import upsert_rows

CHINA_TZ = timezone(timedelta(hours=8))
SINA_LIST_URL = (
    "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
    "Market_Center.getHQNodeData"
)
SINA_KLINE_URL = (
    "https://quotes.sina.cn/cn/api/json_v2.php/"
    "CN_MarketDataService.getKLineData"
)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://finance.sina.com.cn/",
}


def _dec(value: Any) -> Decimal | None:
    if value is None or value == "" or value == "-":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _dedupe_rows(
    rows: list[dict[str, Any]], keys: tuple[str, ...]
) -> list[dict[str, Any]]:
    """同一批 upsert 里不能出现重复业务键，分页抓取可能返回重复证券。"""

    unique: dict[tuple[Any, ...], dict[str, Any]] = {}
    for row in rows:
        unique[tuple(row[key] for key in keys)] = row
    return list(unique.values())


def _quote_time(day: date, clock: str | None) -> datetime:
    try:
        parsed = datetime.strptime(str(clock), "%H:%M:%S").time()
        return datetime.combine(day, parsed, tzinfo=CHINA_TZ)
    except (TypeError, ValueError):
        return datetime.now(CHINA_TZ)


def _to_symbol(sina_symbol: str) -> tuple[str, str, str] | None:
    text = str(sina_symbol).lower()
    if len(text) < 8:
        return None
    prefix, code = text[:2], text[2:]
    market = {"sh": "SH", "sz": "SZ", "bj": "BJ"}.get(prefix)
    if market is None:
        return None
    return f"{code}.{market}", market, code


def _board_from_code(code: str) -> str:
    if code.startswith(("688", "689")):
        return "科创板"
    if code.startswith(("300", "301")):
        return "创业板"
    if code.startswith(("8", "4", "920")):
        return "北交所"
    return "主板"


async def _get_json(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, Any],
    retries: int = 3,
) -> Any:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = await client.get(url, params=params, headers=HEADERS)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            # 网络抖动/限流/返回非 JSON 时重试
            last_error = exc
            await asyncio.sleep(1 + attempt)
    raise RuntimeError(f"新浪接口请求失败: {last_error}")


async def _get_text(
    client: httpx.AsyncClient,
    url: str,
    retries: int = 3,
) -> str:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = await client.get(url, headers=HEADERS)
            response.raise_for_status()
            return response.content.decode("gbk", errors="ignore")
        except (httpx.HTTPError, ValueError) as exc:
            last_error = exc
            await asyncio.sleep(1 + attempt)
    raise RuntimeError(f"新浪批量行情请求失败: {last_error}")


async def fetch_spot(
    client: httpx.AsyncClient,
    limit: int = 200,
    include_bj: bool = False,
) -> list[dict[str, Any]]:
    nodes = ("hs_a",) if include_bj else ("sh_a", "sz_a")
    items: list[dict[str, Any]] = []
    page_size = 100

    for node in nodes:
        node_items: list[dict[str, Any]] = []
        page = 1
        while len(node_items) < limit:
            data = await _get_json(
                client,
                SINA_LIST_URL,
                {
                    "page": page,
                    "num": page_size,
                    "sort": "mktcap",
                    "asc": "0",
                    "node": node,
                },
            )
            if not data:
                break
            node_items.extend(data)
            if len(data) < page_size:
                break
            page += 1
            await asyncio.sleep(0.2)
        items.extend(node_items)
        if include_bj:
            break

    if not include_bj:
        # 两个市场分别按市值倒序取，合并后再按市值截断
        items.sort(
            key=lambda item: float(item.get("mktcap") or 0),
            reverse=True,
        )
    return items[:limit]


INDEX_MAP = {
    "sh000001": "SH000001",
    "sz399001": "SZ399001",
    "sh000300": "SH000300",
}


async def sync_indices(
    db: AsyncSession,
    client: httpx.AsyncClient,
    trade_date: date,
) -> int:
    """同步三大指数最新行情。"""

    response = await client.get(
        "https://hq.sinajs.cn/list=s_sh000001,s_sz399001,s_sh000300",
        headers=HEADERS,
    )
    response.raise_for_status()
    text = response.content.decode("gbk", errors="ignore")

    rows = []
    for line in text.splitlines():
        match = re.search(r'hq_str_s_(\w+)="([^"]*)"', line)
        if not match:
            continue
        code = INDEX_MAP.get(match.group(1))
        if code is None:
            continue
        parts = match.group(2).split(",")
        if len(parts) < 6:
            continue
        amount = _dec(parts[5])
        rows.append(
            {
                "code": code,
                "name": parts[0].strip(),
                "trade_date": trade_date,
                "price": _dec(parts[1]),
                "pct_chg": _dec(parts[3]),
                "amount": amount * Decimal(10000)
                if amount is not None
                else None,
                "source": "sina",
            }
        )
    return await upsert_rows(db, IndexQuote, rows, ["code"])


async def fetch_kline(
    client: httpx.AsyncClient, sina_symbol: str, days: int = 120
) -> list[dict[str, Any]]:
    data = await _get_json(
        client,
        SINA_KLINE_URL,
        {"symbol": sina_symbol, "scale": 240, "ma": "no", "datalen": days},
    )
    return data if isinstance(data, list) else []


def _latest_trade_date(bars: list[dict[str, Any]]) -> date | None:
    if not bars:
        return None
    try:
        return datetime.strptime(bars[-1]["day"], "%Y-%m-%d").date()
    except (KeyError, TypeError, ValueError):
        return None


async def _fetch_latest_trade_date(client: httpx.AsyncClient) -> date | None:
    bars = await fetch_kline(client, "sh000001", days=2)
    return _latest_trade_date(bars)


async def fetch_quote_date(client: httpx.AsyncClient) -> date | None:
    """从上证指数实时报价里取行情日期。

    日 K 接口在盘中可能还没有当天这一根，直接用它会导致盘中价格写到上一交易日；
    实时报价的末尾带日期字段，节假日也会返回最近交易日。
    """

    try:
        response = await client.get(
            "https://hq.sinajs.cn/list=sh000001",
            headers=HEADERS,
        )
        response.raise_for_status()
        text = response.content.decode("gbk", errors="ignore")
        match = re.search(
            r"(\d{4}-\d{2}-\d{2}),\d{2}:\d{2}:\d{2}", text
        )
        if match:
            return datetime.strptime(match.group(1), "%Y-%m-%d").date()
    except (httpx.HTTPError, ValueError):
        return None
    return None


async def sync_sina(
    db: AsyncSession,
    limit: int = 200,
    history_days: int = 120,
    include_bj: bool = False,
    history_limit: int = 200,
    build_snapshot: bool = True,
) -> dict[str, int]:
    async with httpx.AsyncClient(timeout=25, follow_redirects=True) as client:
        spot_items = await fetch_spot(
            client, limit=limit, include_bj=include_bj
        )
        if not spot_items:
            raise RuntimeError("新浪返回空列表")

        security_map: dict[str, dict[str, Any]] = {}
        quote_rows: list[dict[str, Any]] = []
        basic_rows: list[dict[str, Any]] = []
        intraday_rows: list[dict[str, Any]] = []
        latest_date = (
            await fetch_quote_date(client)
            or await _fetch_latest_trade_date(client)
            or datetime.now(CHINA_TZ).date()
        )

        try:
            index_count = await sync_indices(db, client, latest_date)
        except (httpx.HTTPError, SQLAlchemyError, ValueError) as exc:
            print(f"  指数行情同步失败：{exc}")
            index_count = 0

        for index, item in enumerate(spot_items):
            mapped = _to_symbol(str(item.get("symbol", "")))
            if mapped is None:
                continue
            symbol, market, code = mapped
            name = str(item.get("name") or "")
            sina_symbol = str(item.get("symbol"))

            security_map[symbol] = {
                "symbol": symbol,
                "code": code,
                "name": name,
                "market": market,
                "board": _board_from_code(code),
                "industry": None,
                "list_date": None,
                "status": "listed",
                "is_st": "ST" in name.upper(),
            }

            stock_quotes: dict[date, dict[str, Any]] = {}
            if index < history_limit:
                bars = await fetch_kline(client, sina_symbol, days=history_days)
                previous_close: Decimal | None = None
                for bar in bars:
                    close = _dec(bar.get("close"))
                    open_price = _dec(bar.get("open"))
                    high = _dec(bar.get("high"))
                    low = _dec(bar.get("low"))
                    volume = _dec(bar.get("volume"))
                    pct_chg = None
                    if (
                        previous_close is not None
                        and previous_close != 0
                        and close is not None
                    ):
                        pct_chg = (close / previous_close - 1) * Decimal(100)
                    bar_date = datetime.strptime(bar["day"], "%Y-%m-%d").date()
                    if bar_date >= latest_date:
                        # 最新交易日用完整 spot 快照覆盖，避免成交额/换手缺失
                        previous_close = close
                        continue
                    stock_quotes[bar_date] = {
                        "symbol": symbol,
                        "trade_date": bar_date,
                        "open": open_price,
                        "high": high,
                        "low": low,
                        "close": close,
                        "pre_close": previous_close,
                        "volume": int(volume) if volume is not None else None,
                        "amount": None,
                        "pct_chg": pct_chg,
                        "turnover_rate": None,
                        "adj_factor": Decimal(1),
                        "source": "sina",
                    }
                    previous_close = close
                await asyncio.sleep(0.15)

            # 用最新快照覆盖最后一条日线，补上成交额/换手/估值
            if latest_date is not None:
                trade = _dec(item.get("trade"))
                if trade is not None:
                    stock_quotes[latest_date] = {
                        "symbol": symbol,
                        "trade_date": latest_date,
                        "open": _dec(item.get("open")),
                        "high": _dec(item.get("high")),
                        "low": _dec(item.get("low")),
                        "close": trade,
                        "pre_close": _dec(item.get("settlement")),
                        "volume": int(float(item.get("volume") or 0)),
                        "amount": _dec(item.get("amount")),
                        "pct_chg": _dec(item.get("changepercent")),
                        "turnover_rate": _dec(item.get("turnoverratio")),
                        "adj_factor": Decimal(1),
                        "source": "sina",
                    }
                mktcap = _dec(item.get("mktcap"))
                nmc = _dec(item.get("nmc"))
                basic_rows.append(
                    {
                        "symbol": symbol,
                        "trade_date": latest_date,
                        "total_mv": mktcap * Decimal(10000)
                        if mktcap is not None
                        else None,
                        "circ_mv": nmc * Decimal(10000)
                        if nmc is not None
                        else None,
                        "turnover_rate": _dec(item.get("turnoverratio")),
                        "pe_ttm": _dec(item.get("per")),
                        "pb": _dec(item.get("pb")),
                        "source": "sina",
                    }
                )

                if trade is not None:
                    intraday_rows.append(
                        {
                            "trade_date": latest_date,
                            "symbol": symbol,
                            "price_time": _quote_time(
                                latest_date, item.get("ticktime")
                            ),
                            "latest_price": trade,
                            "pre_close": _dec(item.get("settlement")),
                            "pct_chg": _dec(item.get("changepercent")),
                            "volume": int(float(item.get("volume") or 0)),
                            "amount": _dec(item.get("amount")),
                            "quote_level": "minute",
                            "source": "sina",
                        }
                    )
            quote_rows.extend(stock_quotes.values())

            if index % 200 == 0:
                print(f"  已处理 {index + 1}/{len(spot_items)}: {name}")

        counts = {
            "securities": await upsert_rows(
                db,
                Security,
                list(security_map.values()),
                ["symbol"],
                update_columns={
                    "code",
                    "name",
                    "market",
                    "board",
                    "status",
                    "is_st",
                },
            ),
            "quotes": await upsert_rows(
                db,
                DailyQuote,
                _dedupe_rows(quote_rows, ("symbol", "trade_date")),
                ["symbol", "trade_date"],
            ),
            "basics": await upsert_rows(
                db,
                DailyBasic,
                _dedupe_rows(basic_rows, ("symbol", "trade_date")),
                ["symbol", "trade_date"],
            ),
            "intraday": await upsert_rows(
                db,
                IntradaySnapshot,
                _dedupe_rows(intraday_rows, ("trade_date", "symbol")),
                ["trade_date", "symbol"],
            ),
            "indices": index_count,
            "snapshot": 0,
        }

        if build_snapshot and latest_date is not None:
            counts["snapshot"] = await build_snapshot_for_date(
                db, latest_date, snapshot_source="sina"
            )
        return counts


def symbol_to_sina(symbol: str) -> str:
    code, _, market = symbol.upper().partition(".")
    return f"{market.lower()}{code}" if market else symbol.lower()


def _parse_bulk_line(line: str) -> dict[str, Any] | None:
    match = re.search(r'hq_str_(\w+)="([^"]*)"', line)
    if match is None:
        return None
    mapped = _to_symbol(match.group(1))
    if mapped is None:
        return None
    parts = match.group(2).split(",")
    if len(parts) < 32:
        return None

    price = _dec(parts[3])
    pre_close = _dec(parts[2])
    if price is None or price <= 0:
        return None

    try:
        trade_date = datetime.strptime(parts[30], "%Y-%m-%d").date()
    except ValueError:
        return None

    pct_chg = None
    if pre_close is not None and pre_close != 0:
        pct_chg = (price / pre_close - 1) * Decimal(100)

    symbol, _, _ = mapped
    return {
        "symbol": symbol,
        "name": parts[0].strip(),
        "trade_date": trade_date,
        "price_time": _quote_time(trade_date, parts[31]),
        "open": _dec(parts[1]),
        "high": _dec(parts[4]),
        "low": _dec(parts[5]),
        "close": price,
        "pre_close": pre_close,
        "volume": int(float(parts[8])) if parts[8] else None,
        "amount": _dec(parts[9]),
        "pct_chg": pct_chg,
    }


async def fetch_bulk_quotes(
    client: httpx.AsyncClient,
    symbols: list[str],
    batch_size: int = 500,
) -> dict[str, dict[str, Any]]:
    """用新浪批量报价接口一次取多只股票，避免逐页抓列表。"""

    quotes: dict[str, dict[str, Any]] = {}
    for start in range(0, len(symbols), batch_size):
        batch = symbols[start : start + batch_size]
        codes = ",".join(symbol_to_sina(symbol) for symbol in batch)
        text = await _get_text(
            client, f"https://hq.sinajs.cn/list={codes}"
        )
        for line in text.splitlines():
            item = _parse_bulk_line(line)
            if item is not None:
                quotes[item["symbol"]] = item
    return quotes


async def sync_realtime_quotes(
    db: AsyncSession,
    symbols: list[str] | None = None,
    batch_size: int = 500,
) -> dict[str, Any]:
    """批量刷新全市场最新价，只写价量相关表，不重新抓证券列表和估值。"""

    if symbols is None:
        symbols = list(
            (await db.scalars(select(Security.symbol))).all()
        )
    if not symbols:
        return {"quotes": 0, "intraday": 0, "indices": 0, "symbols": 0}

    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        quotes = await fetch_bulk_quotes(client, symbols, batch_size)
        if not quotes:
            raise RuntimeError("新浪批量报价返回空列表")

        trade_date = max(item["trade_date"] for item in quotes.values())
        current = [
            item for item in quotes.values() if item["trade_date"] == trade_date
        ]
        quote_rows = [
            {
                "symbol": item["symbol"],
                "trade_date": trade_date,
                "open": item["open"],
                "high": item["high"],
                "low": item["low"],
                "close": item["close"],
                "pre_close": item["pre_close"],
                "volume": item["volume"],
                "amount": item["amount"],
                "pct_chg": item["pct_chg"],
                "turnover_rate": None,
                "adj_factor": Decimal(1),
                "source": "sina_rt",
            }
            for item in current
        ]
        intraday_rows = [
            {
                "trade_date": trade_date,
                "symbol": item["symbol"],
                "price_time": item["price_time"],
                "latest_price": item["close"],
                "pre_close": item["pre_close"],
                "pct_chg": item["pct_chg"],
                "volume": item["volume"],
                "amount": item["amount"],
                "quote_level": "minute",
                "source": "sina_rt",
            }
            for item in current
        ]

        try:
            index_count = await sync_indices(db, client, trade_date)
        except (httpx.HTTPError, SQLAlchemyError, ValueError):
            index_count = 0

    return {
        "quotes": await upsert_rows(
            db,
            DailyQuote,
            _dedupe_rows(quote_rows, ("symbol", "trade_date")),
            ["symbol", "trade_date"],
        ),
        "intraday": await upsert_rows(
            db,
            IntradaySnapshot,
            _dedupe_rows(intraday_rows, ("trade_date", "symbol")),
            ["trade_date", "symbol"],
        ),
        "indices": index_count,
        "trade_date": trade_date.isoformat(),
        "symbols": len(current),
    }


async def fetch_and_store_kline(
    db: AsyncSession,
    symbol: str,
    days: int = 120,
) -> int:
    """按需拉取单只股票历史日 K 并入库（低频率、单股票）。"""

    sina_symbol = symbol_to_sina(symbol)
    async with httpx.AsyncClient(timeout=25, follow_redirects=True) as client:
        bars = await fetch_kline(client, sina_symbol, days=days)
    if not bars:
        return 0

    rows: list[dict[str, Any]] = []
    previous_close: Decimal | None = None
    for bar in bars:
        close = _dec(bar.get("close"))
        open_price = _dec(bar.get("open"))
        high = _dec(bar.get("high"))
        low = _dec(bar.get("low"))
        volume = _dec(bar.get("volume"))
        pct_chg = None
        if (
            previous_close is not None
            and previous_close != 0
            and close is not None
        ):
            pct_chg = (close / previous_close - 1) * Decimal(100)
        rows.append(
            {
                "symbol": symbol.upper(),
                "trade_date": datetime.strptime(bar["day"], "%Y-%m-%d").date(),
                "open": open_price,
                "high": high,
                "low": low,
                "close": close,
                "pre_close": previous_close,
                "volume": int(volume) if volume is not None else None,
                "amount": None,
                "pct_chg": pct_chg,
                "turnover_rate": None,
                "adj_factor": Decimal(1),
                "source": "sina",
            }
        )
        previous_close = close

    return await upsert_rows(
        db, DailyQuote, rows, ["symbol", "trade_date"]
    )
