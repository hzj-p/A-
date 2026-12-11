"""回答生成：把结构化查询结果交给模型写成自然中文。

模型只负责表达，不能引入结构化结果之外的数字。
"""

from __future__ import annotations

import json
from typing import Any

from app.services.llm import LLMClient

SYSTEM_PROMPT = """你是“A股研究助手”，一个友好、自然的中文 AI 助手。
你可以和用户闲聊，也可以帮用户查行情、筛股票、看公告和财务数据。

规则：
1. 普通问候、闲聊、术语解释：自然回答，不要机械复述固定话术。
2. 数据查询：只能使用“结构化结果”里的数字，不得编造或补充结果外的事实。
3. 回答简洁、口语化，先给结论，再给关键数据；数据较多时概括前几名。
4. 涉及行情时说明数据日期；不要给投资建议或收益承诺。
5. 不知道或数据缺失时直接说明，不要猜。
"""


def _trim_rows(rows: list[dict[str, Any]], limit: int = 10) -> list[dict[str, Any]]:
    fields = (
        "code",
        "name",
        "latest_price",
        "pct_chg",
        "amount",
        "total_mv",
        "pe_ttm",
        "roe",
        "revenue_yoy",
        "net_profit_yoy",
    )
    return [
        {field: row.get(field) for field in fields if field in row}
        for row in rows[:limit]
    ]


def _data_context(result: Any) -> str:
    intent = (result.plan or {}).get("intent")
    if result.rows:
        payload = {
            "intent": intent,
            "trade_date": (result.plan or {}).get("trade_date"),
            "total": result.total or len(result.rows),
            "rows": _trim_rows(result.rows),
            "citations": result.citations,
        }
        return json.dumps(payload, ensure_ascii=False)
    return result.text


def build_answer_messages(
    message: str,
    history: list[dict[str, str]],
    result: Any,
) -> list[dict[str, str]]:
    intent = (result.plan or {}).get("intent")
    if result.rows:
        user_content = (
            f"用户问题：{message}\n"
            f"结构化结果：{_data_context(result)}\n"
            "请用自然中文回答；引用数据日期和命中数量；"
            "只使用结构化结果里的数字；不要给投资建议。"
        )
    elif intent in {"announcement", "market"} and result.text:
        user_content = (
            f"用户问题：{message}\n"
            f"已有结果：{result.text}\n"
            "请用自然中文简洁回答，不要编造结果之外的事实。"
        )
    else:
        user_content = message

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history[-6:])
    messages.append({"role": "user", "content": user_content})
    return messages


async def compose_answer(
    message: str,
    history: list[dict[str, str]],
    result: Any,
) -> tuple[str, dict[str, Any]]:
    client = LLMClient()
    if not client.configured:
        return result.text, {}

    messages = build_answer_messages(message, history, result)

    try:
        response = await client.complete(messages, max_tokens=512)
    except Exception:
        return result.text, {}

    text = (response.get("text") or "").strip()
    if not text:
        return result.text, {}
    return text, response
