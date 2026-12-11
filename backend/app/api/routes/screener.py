import csv
import io
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
from app.mock_data import MOCK_STOCKS, MOCK_TRADE_DATE
from app.schemas.screener import ScreenerExportRequest, ScreenerQueryRequest
from app.services.market_data import query_screener_from_db

router = APIRouter(prefix="/screener", tags=["screener"])

FIELDS: list[dict] = [
    {"field": "code", "label": "代码", "type": "string", "filterable": True, "sortable": True},
    {"field": "name", "label": "名称", "type": "string", "filterable": True, "sortable": True},
    {"field": "market", "label": "市场", "type": "enum", "filterable": True, "sortable": True},
    {"field": "board", "label": "板块", "type": "enum", "filterable": True, "sortable": True},
    {"field": "industry", "label": "行业", "type": "string", "filterable": True, "sortable": True},
    {"field": "is_st", "label": "ST", "type": "bool", "filterable": True, "sortable": True},
    {"field": "latest_price", "label": "最新价", "type": "number", "unit": "元", "filterable": True, "sortable": True},
    {"field": "pct_chg", "label": "涨跌幅", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "ret_5d", "label": "5 日涨幅", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "ret_20d", "label": "20 日涨幅", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "ret_60d", "label": "60 日涨幅", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "amplitude", "label": "振幅", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "volume_ratio", "label": "量比", "type": "number", "unit": "倍", "filterable": True, "sortable": True},
    {"field": "amount", "label": "成交额", "type": "number", "unit": "元", "filterable": True, "sortable": True},
    {"field": "avg_amount_20d", "label": "20 日均成交额", "type": "number", "unit": "元", "filterable": True, "sortable": True},
    {"field": "turnover_rate", "label": "换手率", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "total_mv", "label": "总市值", "type": "number", "unit": "元", "filterable": True, "sortable": True},
    {"field": "circ_mv", "label": "流通市值", "type": "number", "unit": "元", "filterable": True, "sortable": True},
    {"field": "margin_balance", "label": "融资余额", "type": "number", "unit": "元", "filterable": True, "sortable": True},
    {"field": "margin_net_buy", "label": "融资净买入", "type": "number", "unit": "元", "filterable": True, "sortable": True},
    {"field": "northbound_hold_market_cap", "label": "北向持股市值", "type": "number", "unit": "元", "filterable": True, "sortable": True},
    {"field": "northbound_hold_ratio", "label": "北向持股比例", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "holder_num", "label": "股东户数", "type": "number", "filterable": True, "sortable": True},
    {"field": "holder_num_change_ratio", "label": "股东户数变化", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "dividend_yield", "label": "股息率", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "pledge_ratio", "label": "质押比例", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "next_unlock_ratio", "label": "下次解禁占比", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "pe_ttm", "label": "PE TTM", "type": "number", "unit": "倍", "filterable": True, "sortable": True},
    {"field": "pb", "label": "PB", "type": "number", "unit": "倍", "filterable": True, "sortable": True},
    {"field": "roe", "label": "ROE", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "revenue_yoy", "label": "营收同比", "type": "number", "unit": "%", "filterable": True, "sortable": True},
    {"field": "net_profit_yoy", "label": "归母净利润同比", "type": "number", "unit": "%", "filterable": True, "sortable": True},
]


def _compare(value: Any, op: str, target: Any, bounds: str = "inclusive") -> bool:
    if value is None:
        return False
    if op == "eq":
        return value == target
    if op == "ne":
        return value != target
    if op == "gt":
        return value > target
    if op == "gte":
        return value >= target
    if op == "lt":
        return value < target
    if op == "lte":
        return value <= target
    if op == "in":
        return value in target
    if op == "not_in":
        return value not in target
    if op == "contains":
        return str(target) in str(value)
    if op == "between" and isinstance(target, list) and len(target) == 2:
        low, high = target
        if bounds == "exclusive":
            return low < value < high
        if bounds == "left_open":
            return low < value <= high
        if bounds == "right_open":
            return low <= value < high
        return low <= value <= high
    return False


@router.get("/fields")
async def fields() -> dict:
    return {
        "fields": FIELDS,
        "trade_date": MOCK_TRADE_DATE,
        "export_enabled": settings.export_enabled,
        "max_export_rows": settings.max_export_rows,
    }


EXPORT_COLUMNS = (
    ("code", "代码"),
    ("name", "名称"),
    ("market", "市场"),
    ("board", "板块"),
    ("industry", "行业"),
    ("trade_status", "交易状态"),
    ("is_st", "ST"),
    ("latest_price", "最新价"),
    ("pct_chg", "涨跌幅%"),
    ("ret_5d", "5日涨幅%"),
    ("ret_20d", "20日涨幅%"),
    ("ret_60d", "60日涨幅%"),
    ("amplitude", "振幅%"),
    ("volume_ratio", "量比"),
    ("high_120d", "120日最高"),
    ("low_120d", "120日最低"),
    ("avg_amount_20d", "20日均成交额"),
    ("margin_balance", "融资余额"),
    ("margin_net_buy", "融资净买入"),
    ("northbound_hold_market_cap", "北向持股市值"),
    ("northbound_hold_ratio", "北向持股比例%"),
    ("holder_num", "股东户数"),
    ("holder_num_change_ratio", "股东户数变化%"),
    ("dividend_yield", "股息率%"),
    ("pledge_ratio", "质押比例%"),
    ("next_unlock_ratio", "下次解禁占比%"),
    ("amount", "成交额"),
    ("total_mv", "总市值"),
    ("circ_mv", "流通市值"),
    ("turnover_rate", "换手率%"),
    ("pe_ttm", "PE TTM"),
    ("pb", "PB"),
    ("roe", "ROE%"),
    ("revenue_yoy", "营收同比%"),
    ("net_profit_yoy", "净利润同比%"),
    ("price_time", "行情时间"),
    ("quote_level", "行情级别"),
    ("source", "来源"),
)


def _csv_value(field: str, value: Any) -> Any:
    if value is None:
        return ""
    if field == "is_st":
        return "是" if value else "否"
    return value


@router.post("/export")
async def export(
    payload: ScreenerExportRequest,
    db: AsyncSession = Depends(get_db),
) -> Response:
    if not settings.export_enabled:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "feature_disabled",
                "message": "当前环境未开放导出",
            },
        )

    result = await query_screener_from_db(
        db,
        payload.dsl or {},
        page=1,
        page_size=settings.max_export_rows,
    )
    if result is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "missing_data", "message": "数据库暂无可用快照"},
        )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([label for _, label in EXPORT_COLUMNS])
    for row in result["rows"]:
        writer.writerow(
            [_csv_value(field, row.get(field)) for field, _ in EXPORT_COLUMNS]
        )

    filename = f"screener_{result['trade_date'].replace('-', '')}.csv"
    return Response(
        content=("﻿" + output.getvalue()).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Export-Rows": str(len(result["rows"])),
        },
    )


@router.post("/query")
async def query(
    payload: ScreenerQueryRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    stored = await query_screener_from_db(
        db,
        payload.dsl or {},
        page=payload.page,
        page_size=payload.page_size,
    )
    if stored is not None:
        return stored

    dsl = payload.dsl or {}
    rows = [dict(row) for row in MOCK_STOCKS]

    for item in dsl.get("filters", []):
        field = item.get("field")
        op = item.get("op")
        value = item.get("value")
        bounds = item.get("bounds", "inclusive")
        if not field or not op:
            continue
        rows = [
            row
            for row in rows
            if _compare(row.get(field), op, value, bounds)
        ]

    sort_items = dsl.get("sort") or [{"field": "total_mv", "direction": "desc"}]
    sort_field = sort_items[0].get("field", "total_mv")
    sort_direction = sort_items[0].get("direction", "desc")
    if sort_direction == "desc":
        rows.sort(
            key=lambda row: (
                row.get(sort_field) is None,
                -(row.get(sort_field) or 0),
                row["symbol"],
            )
        )
    else:
        rows.sort(
            key=lambda row: (
                row.get(sort_field) is None,
                row.get(sort_field) or 0,
                row["symbol"],
            )
        )

    total = len(rows)
    page = max(1, payload.page)
    page_size = min(max(1, payload.page_size), 200)
    start = (page - 1) * page_size
    paged = rows[start : start + page_size]

    return {
        "trade_date": MOCK_TRADE_DATE,
        "snapshot_id": "mock-snapshot",
        "total": total,
        "page": page,
        "page_size": page_size,
        "rows": paged,
        "warnings": ["开发期 mock 数据，不代表真实行情"],
        "missing_count": 0,
        "elapsed_ms": 1,
    }
