"""自然语言问句 → 受控 QueryPlan。

模型只负责识别意图和条件，不生成 SQL；后端会再做白名单校验。
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from app.services.llm import LLMClient
from app.services.plan_cache import plan_cache

ALLOWED_INTENTS = {
    "ranking",
    "screener",
    "stock_detail",
    "quote",
    "market",
    "announcement",
    "term_explain",
    "chitchat",
}
ALLOWED_METRICS = {
    "pct_chg",
    "amount",
    "turnover_rate",
    "total_mv",
    "ret_5d",
    "ret_20d",
    "ret_60d",
    "volume_ratio",
    "amplitude",
    "dividend_yield",
    "pledge_ratio",
    "holder_num_change_ratio",
    "margin_balance",
    "margin_net_buy",
    "northbound_hold_market_cap",
    "northbound_hold_ratio",
}
ALLOWED_OPS = {
    "eq",
    "ne",
    "gt",
    "gte",
    "lt",
    "lte",
    "between",
    "in",
    "not_in",
    "contains",
}
ALLOWED_FIELDS = {
    "is_st",
    "pe_ttm",
    "pb",
    "total_mv",
    "circ_mv",
    "turnover_rate",
    "amount",
    "pct_chg",
    "ret_5d",
    "ret_20d",
    "ret_60d",
    "amplitude",
    "volume_ratio",
    "high_120d",
    "low_120d",
    "avg_amount_20d",
    "margin_balance",
    "margin_net_buy",
    "northbound_hold_market_cap",
    "northbound_hold_ratio",
    "holder_num",
    "holder_num_change_ratio",
    "dividend_yield",
    "pledge_ratio",
    "next_unlock_ratio",
    "industry",
    "roe",
    "revenue_yoy",
    "net_profit_yoy",
    "close",
    "name",
    "code",
    "market",
    "board",
    "trade_status",
}
ALLOWED_BOUNDS = {"inclusive", "exclusive", "left_open", "right_open"}

SYSTEM_PROMPT = """你是 A 股研究助手的查询解析器。只输出 JSON，不要 markdown，不要解释。

当前日期：{today}
最近交易日：{latest_date}
上一轮计划（没有则为 null）：
{previous_plan}

可用字段：
is_st(bool), pe_ttm, pb, total_mv, circ_mv, turnover_rate, amount, pct_chg,
ret_5d, ret_20d, ret_60d, amplitude, volume_ratio, high_120d, low_120d,
avg_amount_20d, margin_balance, margin_net_buy, northbound_hold_market_cap,
northbound_hold_ratio, holder_num, holder_num_change_ratio, dividend_yield,
pledge_ratio, next_unlock_ratio, roe, revenue_yoy, net_profit_yoy, close,
name, code, market, board, industry, trade_status。
industry 是一级行业名称（如食品饮料、电子、医药生物）；用户说白酒、半导体等细分行业时，
请映射到对应一级行业再用 contains 过滤。

可用运算符：
eq, ne, gt, gte, lt, lte, between, in, not_in, contains。

输出 schema：
{{
  "intent": "ranking|screener|stock_detail|quote|market|announcement|term_explain|chitchat",
  "mode": "eod|intraday",
  "metric": "pct_chg|amount|turnover_rate|total_mv|ret_5d|ret_20d|ret_60d|volume_ratio|dividend_yield|pledge_ratio|margin_net_buy|northbound_hold_ratio",
  "direction": "desc|asc",
  "limit": 20,
  "filters": [{{"field": "pe_ttm", "op": "between", "value": [0, 20], "bounds": "exclusive"}}],
  "sort_field": "total_mv",
  "sort_direction": "desc",
  "symbol_query": null,
  "keyword": null,
  "include_st": false
}}

规则：
1. “今日涨幅最多/涨幅榜” → ranking，metric=pct_chg，direction=desc，mode=intraday。
2. “今日成交额前 20” → ranking，metric=amount，limit=20。
3. “PE 0 到 20 非 ST” → screener，filters 包含 pe_ttm between [0,20] 和 is_st eq false。
4. “茅台/平安银行最近公告” → announcement，symbol_query 填用户提到的名称或代码。
   “搜索回购/减持/业绩预告公告” → announcement，keyword 填关键词。
5. “看某只股票/查报价” → stock_detail 或 quote，symbol_query 填名称或代码。
   “融资净买入最多/北向持股比例最高/股息率最高” → ranking，metric 填对应字段，如
   margin_net_buy、northbound_hold_ratio、dividend_yield。
   带行业、估值、财务等条件再取“最高/最多” → screener，条件放 filters，排序放
   sort_field，例如“食品饮料行业 ROE 最高”是 screener + industry + roe。
6. 默认排除 ST 和停牌；用户明确说“包含 ST”或“去掉 ST 条件”时，
   设置 include_st=true，并且不要在 filters 里放 is_st=false。
7. 追问必须继承上一轮计划：例如上一轮筛了 PE，当前说“再加上近 20 日涨幅大于 5%”，
   输出应同时包含上一轮 filters 和新的 ret_20d 条件。
8. 用户明确说“去掉/删除/清空/重置”时，才删除对应条件或清空；否则不要丢条件。
9. 不要编造字段、运算符或数值；不确定时 intent=chitchat。
10. 只输出 JSON 对象，不要输出任何其他文字。
"""


class QueryParseError(RuntimeError):
    pass


def _clean_json(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]
    return text


def _normalize(plan: dict[str, Any], latest_date: str) -> dict[str, Any]:
    if not isinstance(plan, dict):
        raise QueryParseError("模型没有返回 JSON 对象")

    intent = plan.get("intent")
    if intent not in ALLOWED_INTENTS:
        intent = "chitchat"

    mode = plan.get("mode") if plan.get("mode") in {"eod", "intraday"} else "eod"
    metric = plan.get("metric")
    if metric not in ALLOWED_METRICS:
        metric = "pct_chg"

    direction = plan.get("direction")
    if direction not in {"asc", "desc"}:
        direction = "desc"

    try:
        limit = int(plan.get("limit") or 20)
    except (TypeError, ValueError):
        limit = 20
    limit = max(1, min(limit, 50))

    filters: list[dict[str, Any]] = []
    for item in plan.get("filters") or []:
        if not isinstance(item, dict):
            continue
        field = item.get("field")
        op = item.get("op")
        if field not in ALLOWED_FIELDS or op not in ALLOWED_OPS:
            continue
        value = item.get("value")
        if op == "between" and (
            not isinstance(value, list) or len(value) != 2
        ):
            continue
        bounds = item.get("bounds")
        if bounds not in ALLOWED_BOUNDS:
            bounds = "inclusive"
        filters.append(
            {"field": field, "op": op, "value": value, "bounds": bounds}
        )

    if intent == "ranking" and any(
        item["field"] not in {"is_st", "trade_status"} for item in filters
    ):
        # ranking 执行器不带条件过滤；带行业/估值等条件时走 screener。
        intent = "screener"

    include_st = bool(plan.get("include_st"))
    if intent in {"ranking", "screener"}:
        has_st_filter = any(item["field"] == "is_st" for item in filters)
        if not has_st_filter and not include_st:
            filters.insert(0, {"field": "is_st", "op": "eq", "value": False})
        has_status_filter = any(
            item["field"] == "trade_status" for item in filters
        )
        if not has_status_filter:
            filters.append(
                {
                    "field": "trade_status",
                    "op": "eq",
                    "value": "trading",
                    "bounds": "inclusive",
                }
            )

    sort_field = plan.get("sort_field")
    if sort_field not in ALLOWED_FIELDS:
        sort_field = metric if intent == "ranking" else "total_mv"
    sort_direction = plan.get("sort_direction")
    if sort_direction not in {"asc", "desc"}:
        sort_direction = direction

    symbol_query = plan.get("symbol_query")
    if not isinstance(symbol_query, str) or not symbol_query.strip():
        symbol_query = None

    keyword = plan.get("keyword")
    if not isinstance(keyword, str) or not keyword.strip():
        keyword = None
    else:
        keyword = keyword.strip()

    return {
        "intent": intent,
        "mode": mode,
        "metric": metric,
        "direction": direction,
        "limit": limit,
        "filters": filters,
        "sort_field": sort_field,
        "sort_direction": sort_direction,
        "symbol_query": symbol_query,
        "keyword": keyword,
        "include_st": include_st,
        "as_of": latest_date,
    }


def _cache_key(
    message: str,
    latest_date: str,
    previous_plan: dict[str, Any] | None,
) -> str:
    text = re.sub(r"\s+", "", message.strip().lower())
    text = text.strip("，。！？,.!?")
    previous = (
        json.dumps(previous_plan, ensure_ascii=False, sort_keys=True)
        if previous_plan
        else ""
    )
    digest = hashlib.sha256(
        f"{text}|{previous}".encode()
    ).hexdigest()
    return f"plan:v1:{latest_date}:{digest}"


def _cache_usage() -> dict[str, Any]:
    return {
        "tokens_in": 0,
        "tokens_out": 0,
        "cached_tokens": 0,
        "cost_usd": 0,
        "configured": True,
        "cache_hit": True,
    }


async def parse_query(
    message: str,
    latest_date: str,
    today: str,
    previous_plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cache_key = _cache_key(message, latest_date, previous_plan)
    cached = plan_cache.get(cache_key)
    if cached is not None:
        cached["as_of"] = latest_date
        return {
            "plan": cached,
            "usage": _cache_usage(),
            "cache_hit": True,
        }

    client = LLMClient()
    if not client.configured:
        raise QueryParseError("LLM 未配置")

    previous_text = (
        json.dumps(previous_plan, ensure_ascii=False)
        if previous_plan
        else "null"
    )
    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT.format(
                today=today,
                latest_date=latest_date,
                previous_plan=previous_text,
            ),
        },
        {"role": "user", "content": message},
    ]
    raw_plan = None
    response = None
    last_error: str | None = None
    for attempt in range(2):
        response = await client.complete(
            messages, max_tokens=1024, json_mode=True
        )
        text = response.get("text") or ""
        if not text:
            last_error = "模型返回空内容"
            continue
        try:
            raw_plan = json.loads(_clean_json(text))
            break
        except json.JSONDecodeError:
            last_error = "模型返回的不是合法 JSON"
            if attempt == 0:
                messages = messages + [
                    {
                        "role": "user",
                        "content": "请只输出合法 JSON 对象，不要 markdown 和解释。",
                    }
                ]
    if raw_plan is None:
        raise QueryParseError(last_error or "模型解析失败")

    plan = _normalize(raw_plan, latest_date)
    plan_cache.set(cache_key, plan)
    return {
        "plan": plan,
        "usage": response,
        "cache_hit": False,
    }
