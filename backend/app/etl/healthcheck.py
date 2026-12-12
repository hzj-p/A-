"""数据健康检查 CLI。

用法：
    python -m app.etl.healthcheck
    python -m app.etl.healthcheck --strict
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from app.db.session import SessionLocal
from app.services.ops import get_data_health, notify_ops


async def main() -> None:
    parser = argparse.ArgumentParser(description="检查数据新鲜度与数据质量")
    parser.add_argument("--strict", action="store_true", help="warning 也返回非零")
    args = parser.parse_args()

    async with SessionLocal() as db:
        health = await get_data_health(db)

    print(json.dumps(health, ensure_ascii=False, indent=2))
    failed = health["status"] == "error" or (
        args.strict and health["status"] == "warning"
    )
    if failed:
        await notify_ops(
            "error" if health["status"] == "error" else "warning",
            "数据健康检查未通过",
            f"整体状态: {health['status']}",
            {"datasets": health["datasets"]},
        )
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    asyncio.run(main())
