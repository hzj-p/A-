"""查看数据库里的数据概况。

用法：
    python -m app.etl.status
"""

import asyncio
import json

from app.db.session import SessionLocal
from app.services.market_data import get_data_status


async def main() -> None:
    async with SessionLocal() as db:
        status = await get_data_status(db)
        print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
