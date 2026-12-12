"""对话编排：自然语言 → QueryPlan → 数据库结果 → 回答素材。

模型只负责解析，不负责执行和写最终数字。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Security
from app.services.answer import build_answer_messages, compose_answer
from app.services.market_data import (
    get_announcements_from_db,
    get_rankings_from_db,
    get_stock_from_db,
    latest_snapshot_date,
    query_screener_from_db,
    search_announcements_from_db,
)
from app.services.nl_query import parse_query
from app.services.ranking import find_stock, get_market_overview, get_rankings

CHINA_TZ = timezone(timedelta(hours=8))

METRIC_LABELS = {
    "pct_chg": "涨跌幅",
    "amount": "成交额",
    "turnover_rate": "换手率",
    "total_mv": "总市值",
    "ret_5d": "5 日涨幅",
    "ret_20d": "20 日涨幅",
    "ret_60d": "60 日涨幅",
    "volume_ratio": "量比",
    "amplitude": "振幅",
    "dividend_yield": "股息率",
    "pledge_ratio": "质押比例",
    "holder_num_change_ratio": "股东户数变化",
    "margin_balance": "融资余额",
    "margin_net_buy": "融资净买入",
    "northbound_hold_market_cap": "北向持股市值",
    "northbound_hold_ratio": "北向持股比例",
}

RANKING_COLUMNS = [
    {"field": "code", "label": "代码"},
    {"field": "name", "label": "名称"},
    {"field": "latest_price", "label": "最新价", "unit": "元"},
    {"field": "pct_chg", "label": "涨跌幅", "unit": "%"},
    {"field": "amount", "label": "成交额", "unit": "元"},
    {"field": "total_mv", "label": "总市值", "unit": "元"},
]


@dataclass
class ChatResult:
    plan: dict[str, Any]
    rows: list[dict[str, Any]] = field(default_factory=list)
    columns: list[dict[str, Any]] = field(default_factory=list)
    citations: list[dict[str, Any]] = field(default_factory=list)
    text: str = ""
    usage: dict[str, Any] = field(default_factory=dict)
    status: str = "ok"
    total: int = 0
    answer_messages: list[dict[str, str]] = field(default_factory=list)


SIMPLE_CHITCHAT = {
    "你好",
    "您好",
    "hi",
    "hello",
    "你是谁",
    "你叫什么",
    "谢谢",
    "再见",
    "在吗",
    "早上好",
    "晚上好",
}


def _is_simple_chitchat(message: str) -> bool:
    text = message.strip().lower().rstrip("！!。.？?")
    if text in SIMPLE_CHITCHAT:
        return True
    return len(text) <= 4 and any(
        word in text for word in ("你好", "您好", "hi")
    )


def _empty_usage() -> dict[str, Any]:
    return {
        "tokens_in": 0,
        "tokens_out": 0,
        "cached_tokens": 0,
        "cost_usd": 0,
        "configured": False,
    }


def merge_usage(
    first: dict[str, Any], second: dict[str, Any]
) -> dict[str, Any]:
    merged = dict(first)
    for key in ("tokens_in", "tokens_out", "cached_tokens"):
        merged[key] = int(first.get(key, 0)) + int(second.get(key, 0))
    merged["cost_usd"] = float(first.get("cost_usd", 0)) + float(
        second.get("cost_usd", 0)
    )
    merged["configured"] = bool(
        first.get("configured") or second.get("configured")
    )
    return merged


def _has_field(filters: list[dict[str, Any]], field: str) -> bool:
    return any(item.get("field") == field for item in filters)


def _rule_based_plan(
    message: str,
    previous_plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """LLM 不可用时的兜底解析，保证基本可用，并尽量继承上一轮条件。"""

    text = message.lower()
    mode = "intraday" if any(word in message for word in ("今日", "今天", "盘中")) else "eod"
    metric = "pct_chg"
    intent = "chitchat"
    follow_up = any(
        word in message for word in ("再", "加上", "并且", "同时", "还有", "追加")
    )
    reset = any(word in message for word in ("清空", "重置"))
    previous_intent = previous_plan.get("intent") if previous_plan else None
    include_st = "包含st" in text.replace(" ", "") or (
        "去掉" in message and "st" in text
    )

    filters: list[dict[str, Any]] = []
    if previous_plan and follow_up and not reset:
        filters = [dict(item) for item in previous_plan.get("filters", [])]

    if include_st:
        filters = [item for item in filters if item.get("field") != "is_st"]

    if any(word in message for word in ("涨幅", "涨")):
        intent = "screener" if follow_up and previous_intent == "screener" else "ranking"
        metric = "pct_chg"
        if re.search(r"20\s*日", message) and re.search(r"\d", message):
            filters.append(
                {"field": "ret_20d", "op": "gt", "value": 5}
            )
    elif "成交额" in message:
        intent = "ranking"
        metric = "amount"
    elif "换手" in message:
        intent = "ranking"
        metric = "turnover_rate"
    elif "市值" in message:
        intent = "ranking"
        metric = "total_mv"
    elif any(word in text for word in ("pe", "市盈率")):
        intent = "screener"
        if not _has_field(filters, "pe_ttm"):
            filters.append(
                {
                    "field": "pe_ttm",
                    "op": "between",
                    "value": [0, 20],
                    "bounds": "exclusive",
                }
            )

    if (
        intent in {"ranking", "screener"}
        and not include_st
        and not _has_field(filters, "is_st")
    ):
        filters.insert(0, {"field": "is_st", "op": "eq", "value": False})

    return {
        "intent": intent,
        "mode": mode,
        "metric": metric,
        "direction": "desc",
        "limit": int(previous_plan.get("limit") or 20)
        if previous_plan
        else 20,
        "filters": filters,
        "sort_field": metric if intent == "ranking" else "total_mv",
        "sort_direction": "desc",
        "symbol_query": None,
        "include_st": include_st,
        "as_of": None,
        "fallback": True,
    }


async def _resolve_security(
    db: AsyncSession, query: str
) -> list[Security]:
    text = query.strip()
    if not text:
        return []
    stmt = (
        select(Security)
        .where(
            or_(
                Security.symbol == text.upper(),
                Security.code == text,
                Security.name.contains(text),
            )
        )
        .limit(10)
    )
    return list((await db.scalars(stmt)).all())


def _stock_columns() -> list[dict[str, Any]]:
    return [
        {"field": "code", "label": "代码"},
        {"field": "name", "label": "名称"},
        {"field": "latest_price", "label": "最新价", "unit": "元"},
        {"field": "pct_chg", "label": "涨跌幅", "unit": "%"},
        {"field": "amount", "label": "成交额", "unit": "元"},
        {"field": "pe_ttm", "label": "PE TTM", "unit": "倍"},
        {"field": "total_mv", "label": "总市值", "unit": "元"},
    ]


async def _build_ranking(
    db: AsyncSession, plan: dict[str, Any]
) -> ChatResult:
    metric = plan["metric"]
    mode = plan["mode"]
    limit = plan["limit"]
    exclude_st = not plan.get("include_st", False)

    ranking = await get_rankings_from_db(
        db,
        metric=metric,
        mode=mode,
        limit=limit,
        exclude_st=exclude_st,
    )
    if ranking is None:
        ranking = get_rankings(
            metric=metric,
            mode=mode,
            limit=limit,
            exclude_st=exclude_st,
        )

    rows = ranking["rows"]
    label = METRIC_LABELS.get(metric, "行情")
    mode_label = "盘中" if ranking["mode"] == "intraday" else "日终"
    warnings = ranking.get("warnings") or []
    text = (
        f"按 {ranking['trade_date']} {mode_label}数据，{label}排序，"
        f"共 {ranking['total']} 只；以下为前 {len(rows)} 只。"
    )
    if warnings:
        text += f"（{warnings[0]}）"

    columns = list(RANKING_COLUMNS)
    if metric not in {column["field"] for column in columns}:
        columns.append(
            {"field": metric, "label": label, "unit": ""}
        )

    return ChatResult(
        plan={
            "intent": "ranking",
            "trade_date": ranking["trade_date"],
            "filters": []
            if plan.get("include_st")
            else [{"field": "is_st", "op": "eq", "value": False}],
            "sort": [{"field": metric, "direction": "desc"}],
            "limit": limit,
        },
        rows=rows,
        columns=columns,
        citations=[
            {
                "type": "quote",
                "source": ranking["source"],
                "trade_date": ranking["trade_date"],
                "quote_level": ranking["quote_level"],
            }
        ],
        text=text,
        total=ranking["total"],
    )


async def _build_screener(
    db: AsyncSession, plan: dict[str, Any]
) -> ChatResult:
    limit = plan["limit"]
    sort = [
        {
            "field": plan["sort_field"],
            "direction": plan["sort_direction"],
        }
    ]
    result = await query_screener_from_db(
        db,
        {
            "filters": plan["filters"],
            "sort": sort,
            "limit": limit,
        },
        page=1,
        page_size=limit,
    )
    if result is None:
        return ChatResult(
            plan=plan,
            text="数据库里还没有可筛选的快照，请先运行数据同步。",
        )

    rows = result["rows"]
    columns = list(RANKING_COLUMNS)
    sort_field = plan["sort_field"]
    if sort_field not in {column["field"] for column in columns}:
        columns.append(
            {
                "field": sort_field,
                "label": METRIC_LABELS.get(sort_field, sort_field),
                "unit": "",
            }
        )
    return ChatResult(
        plan={
            "intent": "screener",
            "trade_date": result["trade_date"],
            "filters": plan["filters"],
            "sort": sort,
            "limit": limit,
        },
        rows=rows,
        columns=columns,
        citations=[
            {
                "type": "quote",
                "source": "database",
                "trade_date": result["trade_date"],
                "quote_level": "eod",
            }
        ],
        text=(
            f"按条件筛选，共命中 {result['total']} 只；"
            f"以下为前 {len(rows)} 只。"
        ),
        total=result["total"],
    )


async def _build_stock(
    db: AsyncSession, plan: dict[str, Any], message: str
) -> ChatResult:
    query = plan.get("symbol_query") or message
    matches = await _resolve_security(db, query)
    if len(matches) > 1:
        options = "、".join(
            f"{item.name}（{item.symbol}）" for item in matches[:5]
        )
        return ChatResult(
            plan=plan,
            status="clarification",
            text=f"“{query}”匹配到多只证券，请补充代码：{options}",
        )

    stock = None
    if matches:
        stock = await get_stock_from_db(db, matches[0].symbol)
    if stock is None:
        stock = find_stock(query)
    if stock is None:
        return ChatResult(
            plan=plan,
            text=f"没有找到“{query}”对应的证券。",
        )

    pct = stock.get("pct_chg")
    price = stock.get("latest_price")
    pct_text = f"{pct:+.2f}%" if isinstance(pct, (int, float)) else "—"
    price_text = f"{price:.2f}" if isinstance(price, (int, float)) else "—"
    extras: list[str] = []
    for label, key, signed in (
        ("ROE", "roe", False),
        ("营收同比", "revenue_yoy", True),
        ("归母净利润同比", "net_profit_yoy", True),
    ):
        value = stock.get(key)
        if isinstance(value, (int, float)):
            extras.append(
                f"{label} {value:+.2f}%" if signed else f"{label} {value:.2f}%"
            )
    text = (
        f"{stock.get('name', '')}（{stock.get('symbol', '')}）"
        f"最新价 {price_text}，涨跌幅 {pct_text}。"
    )
    if extras:
        text += "；" + "；".join(extras) + "。"
    return ChatResult(
        plan={
            "intent": "stock_detail",
            "trade_date": stock.get("trade_date") or plan.get("as_of"),
            "symbol": stock.get("symbol"),
        },
        rows=[stock],
        columns=_stock_columns(),
        citations=[
            {
                "type": "quote",
                "source": stock.get("source", "database"),
                "trade_date": stock.get("trade_date")
                or plan.get("as_of")
                or "",
                "quote_level": stock.get("quote_level", "eod"),
            }
        ],
        text=text,
        total=1,
    )


async def _build_announcement(
    db: AsyncSession, plan: dict[str, Any], message: str
) -> ChatResult:
    keyword = plan.get("keyword")
    symbol_query = plan.get("symbol_query")
    matches = []

    if symbol_query:
        matches = await _resolve_security(db, symbol_query)
        if len(matches) > 1:
            options = "、".join(
                f"{item.name}（{item.symbol}）" for item in matches[:5]
            )
            return ChatResult(
                plan=plan,
                status="clarification",
                text=f"“{symbol_query}”匹配到多只证券，请补充代码：{options}",
            )

    if matches:
        security = matches[0]
        items = await get_announcements_from_db(
            db, security.symbol, limit=10
        )
        if items:
            lines = [
                f"{index + 1}. {item['title']}（{item['announce_time'][:10]}）"
                for index, item in enumerate(items[:5])
            ]
            return ChatResult(
                plan={
                    "intent": "announcement",
                    "symbol": security.symbol,
                    "trade_date": plan.get("as_of"),
                },
                citations=[
                    {
                        "type": "announcement",
                        "source": item["source"],
                        "trade_date": item["announce_time"][:10],
                        "url": item["source_url"],
                    }
                    for item in items[:5]
                ],
                text=f"{security.name} 最近公告：\n" + "\n".join(lines),
                total=len(items),
            )
        if not keyword:
            return ChatResult(
                plan={"intent": "announcement", "symbol": security.symbol},
                text=f"{security.name} 最近没有公告。",
            )

    if keyword:
        result = await search_announcements_from_db(
            db,
            keyword=keyword,
            page=1,
            page_size=10,
        )
        if result["total"] == 0:
            return ChatResult(
                plan={"intent": "announcement", "keyword": keyword},
                text=f"没有找到与“{keyword}”相关的公告。",
            )
        lines = [
            f"{index + 1}. {item['name']}（{item['symbol']}）："
            f"{item['title']}（{item['announce_time'][:10]}）"
            for index, item in enumerate(result["items"][:5])
        ]
        return ChatResult(
            plan={"intent": "announcement", "keyword": keyword},
            citations=[
                {
                    "type": "announcement",
                    "source": item["source"],
                    "trade_date": item["announce_time"][:10],
                    "url": item["source_url"],
                }
                for item in result["items"][:5]
            ],
            text=(
                f"找到 {result['total']} 条与“{keyword}”相关的公告：\n"
                + "\n".join(lines)
            ),
            total=result["total"],
        )

    if symbol_query:
        return ChatResult(
            plan=plan,
            text=f"没有找到“{symbol_query}”对应的证券。",
        )
    return ChatResult(
        plan=plan,
        text="请告诉我要查哪只股票的公告，或者公告关键词，例如“回购公告”。",
    )


async def _build_market() -> ChatResult:
    overview = get_market_overview()
    lines = [
        f"{item['name']} {item['price']:.2f}（{item['pct_chg']:+.2f}%）"
        for item in overview["indices"]
    ]
    breadth = overview["breadth"]
    return ChatResult(
        plan={"intent": "market", "trade_date": overview["trade_date"]},
        citations=[
            {
                "type": "market",
                "source": "mock",
                "trade_date": overview["trade_date"],
                "quote_level": "eod",
            }
        ],
        text=(
            f"{overview['trade_date']} 市场概览："
            + "；".join(lines)
            + f"。上涨 {breadth['advances']} 家，下跌 {breadth['declines']} 家。"
        ),
    )


async def prepare_chat_plan(
    db: AsyncSession,
    message: str,
    previous_plan: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """只解析问句，不查业务数据，便于先把 plan 发给前端。"""

    latest = await latest_snapshot_date(db)
    latest_text = (
        latest.isoformat()
        if latest
        else datetime.now(CHINA_TZ).date().isoformat()
    )
    today_text = datetime.now(CHINA_TZ).date().isoformat()
    usage = _empty_usage()

    if _is_simple_chitchat(message):
        plan = {
            "intent": "chitchat",
            "mode": "eod",
            "metric": "pct_chg",
            "direction": "desc",
            "limit": 20,
            "filters": [],
            "sort_field": "total_mv",
            "sort_direction": "desc",
            "symbol_query": None,
            "include_st": False,
            "as_of": latest_text,
            "fallback": False,
        }
    else:
        try:
            parsed = await parse_query(
                message,
                latest_text,
                today_text,
                previous_plan=previous_plan,
            )
            plan = parsed["plan"]
            usage = parsed["usage"]
        except Exception:
            plan = _rule_based_plan(message, previous_plan)
            plan["as_of"] = latest_text

    return plan, usage


async def execute_chat_plan(
    db: AsyncSession,
    message: str,
    plan: dict[str, Any],
    history: list[dict[str, str]] | None = None,
) -> ChatResult:
    """按已解析的 plan 查库，生成表格、引用和兜底回答。"""

    intent = plan.get("intent", "chitchat")
    if intent == "ranking":
        result = await _build_ranking(db, plan)
    elif intent == "screener":
        result = await _build_screener(db, plan)
    elif intent in {"stock_detail", "quote"}:
        result = await _build_stock(db, plan, message)
    elif intent == "market":
        result = await _build_market()
    elif intent == "announcement":
        result = await _build_announcement(db, plan, message)
    elif intent == "term_explain":
        result = ChatResult(
            plan=plan,
            text="这是开发中的术语解释能力，后续会接入字段字典和公告原文。",
        )
    else:
        result = ChatResult(
            plan=plan,
            text=(
                "我可以帮你查行情、筛股票、看榜单。"
                "例如：“今日涨幅最多的股票”“PE 0 到 20 的非 ST 股票”“600519 最新报价”。"
            ),
        )

    result.answer_messages = build_answer_messages(
        message,
        history or [],
        result,
    )
    return result


async def build_chat_result(
    db: AsyncSession,
    message: str,
    previous_plan: dict[str, Any] | None = None,
    history: list[dict[str, str]] | None = None,
    compose: bool = True,
) -> ChatResult:
    plan, usage = await prepare_chat_plan(db, message, previous_plan)
    result = await execute_chat_plan(db, message, plan, history)
    if compose:
        answer_text, answer_usage = await compose_answer(
            message,
            history or [],
            result,
        )
        result.text = answer_text
        result.usage = merge_usage(usage, answer_usage)
    else:
        result.usage = usage
    return result
