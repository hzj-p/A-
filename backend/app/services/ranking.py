from app.core.config import settings
from app.mock_data import MOCK_INDICES, MOCK_STOCKS, MOCK_TRADE_DATE

RANKING_METRICS = {"pct_chg", "amount", "turnover_rate", "total_mv"}


def get_rankings(
    metric: str = "pct_chg",
    mode: str = "eod",
    limit: int = 20,
    exclude_st: bool | None = None,
) -> dict:
    """开发期榜单：从 mock 数据排序。

    真实实现会查 `intraday_snapshot` 或 `stock_daily_snapshot`；
    接口契约与返回字段保持不变。
    """

    if metric not in RANKING_METRICS:
        metric = "pct_chg"
    if mode not in {"eod", "intraday"}:
        mode = "eod"
    if exclude_st is None:
        exclude_st = settings.ranking_default_exclude_st

    limit = max(1, min(limit, settings.ranking_max_limit))
    rows = [dict(row) for row in MOCK_STOCKS]
    total = len(rows)

    if exclude_st:
        rows = [row for row in rows if not row["is_st"]]
    rows = [row for row in rows if row["trade_status"] == "trading"]

    rows.sort(key=lambda row: (row.get(metric) is None, -(row.get(metric) or 0)))
    rows = rows[:limit]

    quote_level = "minute" if mode == "intraday" else "eod"
    price_time = (
        "2026-12-10T14:31:00+08:00"
        if mode == "intraday"
        else "2026-12-10T15:00:00+08:00"
    )
    source = "mock rt_min" if mode == "intraday" else "mock daily"

    for row in rows:
        row["quote_level"] = quote_level
        row["price_time"] = price_time
        row["source"] = source

    return {
        "trade_date": MOCK_TRADE_DATE,
        "mode": mode,
        "quote_level": quote_level,
        "price_time": price_time,
        "source": source,
        "total": total,
        "rows": rows,
        "warnings": [],
    }


def get_market_overview() -> dict:
    advances = sum(1 for row in MOCK_STOCKS if row["pct_chg"] > 0)
    declines = sum(1 for row in MOCK_STOCKS if row["pct_chg"] < 0)
    flats = len(MOCK_STOCKS) - advances - declines
    return {
        "trade_date": MOCK_TRADE_DATE,
        "quote_level": "eod",
        "indices": MOCK_INDICES,
        "breadth": {
            "advances": advances,
            "declines": declines,
            "flats": flats,
            "total": len(MOCK_STOCKS),
        },
        "note": "开发期 mock 数据，不代表真实行情",
    }


def find_stock(query: str) -> dict | None:
    query = query.strip().upper()
    for row in MOCK_STOCKS:
        if row["symbol"].upper() == query or row["code"] == query:
            return dict(row)
    for row in MOCK_STOCKS:
        if query and (query in row["name"].upper() or row["code"].startswith(query)):
            return dict(row)
    return None


def search_stocks(query: str, limit: int = 10) -> list[dict]:
    query = query.strip().upper()
    if not query:
        return []
    matched = [
        row
        for row in MOCK_STOCKS
        if query in row["name"].upper()
        or row["code"].startswith(query)
        or row["symbol"].upper().startswith(query)
    ]
    return [dict(row) for row in matched[:limit]]
