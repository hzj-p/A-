"""QueryPlan 评测：用固定问句集检查意图、字段和排序解析。

用法：
    python -m app.etl.eval_plans
    python -m app.etl.eval_plans --limit 10
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path

from sqlalchemy import func, select

from app.db.models import StockDailySnapshot
from app.db.session import SessionLocal
from app.services.nl_query import parse_query

QUESTIONS = Path(__file__).resolve().parents[2] / "eval" / "questions.json"


def _check(plan: dict, case: dict) -> list[str]:
    failures = []
    intents = set(case.get("intents") or [case["intent"]])
    if plan.get("intent") not in intents:
        failures.append(
            f"intent={plan.get('intent')} 期望 {'/'.join(sorted(intents))}"
        )
    if "metric" in case and plan.get("metric") != case["metric"]:
        failures.append(f"metric={plan.get('metric')} 期望 {case['metric']}")
    if "sort_field" in case and plan.get("sort_field") != case["sort_field"]:
        failures.append(
            f"sort_field={plan.get('sort_field')} 期望 {case['sort_field']}"
        )
    required = set(case.get("fields") or [])
    actual = {
        item.get("field") for item in plan.get("filters") or []
    } | {plan.get("metric"), plan.get("sort_field")}
    missing = required - actual
    if missing:
        failures.append(f"缺少过滤字段 {sorted(missing)}")
    if "symbol" in case:
        text = plan.get("symbol_query") or ""
        if case["symbol"] not in text and text not in case["symbol"]:
            failures.append(f"symbol_query={text} 期望包含 {case['symbol']}")
    if "keyword" in case:
        text = plan.get("keyword") or ""
        if case["keyword"] not in text:
            failures.append(f"keyword={text} 期望包含 {case['keyword']}")
    return failures


async def main() -> None:
    parser = argparse.ArgumentParser(description="QueryPlan 评测")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    cases = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    if args.limit:
        cases = cases[: args.limit]

    async with SessionLocal() as db:
        latest = await db.scalar(
            select(func.max(StockDailySnapshot.trade_date))
        )
    if latest is None:
        raise SystemExit("数据库暂无快照，无法评测")
    latest_date = latest.isoformat()
    today = date.today().isoformat()

    results = []
    passed = 0
    for case in cases:
        try:
            parsed = await parse_query(
                case["message"], latest_date, today
            )
            failures = _check(parsed["plan"], case)
        except Exception as exc:
            failures = [f"解析失败: {exc}"]
        ok = not failures
        passed += int(ok)
        results.append(
            {
                "message": case["message"],
                "ok": ok,
                "failures": failures,
            }
        )
        print(
            f"{'PASS' if ok else 'FAIL'} {case['message']}"
            + (f" | {'; '.join(failures)}" if failures else "")
        )

    summary = {
        "total": len(cases),
        "passed": passed,
        "pass_rate": round(passed / max(1, len(cases)), 4),
    }
    if args.json:
        print(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2))
    else:
        print(summary)
    raise SystemExit(0 if passed == len(cases) else 1)


if __name__ == "__main__":
    asyncio.run(main())
