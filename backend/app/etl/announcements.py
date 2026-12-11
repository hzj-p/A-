"""公告元数据同步：巨潮资讯（原型用）。

只保存标题、披露时间和原文链接，不镜像全文。
"""

from __future__ import annotations

import asyncio
import html
import re
from datetime import date, datetime, timedelta, timezone

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Announcement
from app.etl.upsert import upsert_rows

CHINA_TZ = timezone(timedelta(hours=8))
CNINFO_URL = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "http://www.cninfo.com.cn/new/commonUrl?url=disclosure/list/notice",
}


def _symbol_from_code(code: str) -> str | None:
    if code.startswith("6"):
        return f"{code}.SH"
    if code.startswith(("0", "3")):
        return f"{code}.SZ"
    return None


def _clean_title(value: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", "", value or ""))
    return " ".join(text.split()).strip()


async def sync_announcements(
    db: AsyncSession,
    days: int = 7,
    page_size: int = 30,
    max_pages: int = 50,
) -> int:
    end = date.today()
    start = end - timedelta(days=days)
    se_date = f"{start.isoformat()}~{end.isoformat()}"
    rows_by_key: dict[tuple[str, str], dict] = {}

    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as client:
        for page in range(1, max_pages + 1):
            response = await client.post(
                CNINFO_URL,
                data={
                    "pageNum": page,
                    "pageSize": page_size,
                    "column": "szse",
                    "tabName": "fulltext",
                    "plate": "",
                    "stock": "",
                    "searchkey": "",
                    "secid": "",
                    "category": "",
                    "trade": "",
                    "seDate": se_date,
                    "sortName": "",
                    "sortType": "",
                    "isHLtitle": "true",
                },
                headers=HEADERS,
            )
            response.raise_for_status()
            body = response.json()
            items = body.get("announcements") or []
            total = int(body.get("totalAnnouncement") or 0)
            if not items:
                break

            for item in items:
                code = str(item.get("secCode") or "")
                symbol = _symbol_from_code(code)
                if symbol is None:
                    continue
                title = _clean_title(str(item.get("announcementTitle") or ""))
                adjunct = str(item.get("adjunctUrl") or "").lstrip("/")
                if not title or not adjunct:
                    continue
                try:
                    announce_time = datetime.fromtimestamp(
                        float(item.get("announcementTime")) / 1000,
                        CHINA_TZ,
                    )
                except (TypeError, ValueError, OSError):
                    continue

                source_url = f"https://static.cninfo.com.cn/{adjunct}"
                rows_by_key[("cninfo", source_url)] = {
                    "symbol": symbol,
                    "title": title,
                    "announce_time": announce_time,
                    "source": "cninfo",
                    "source_url": source_url,
                    "category": None,
                }

            print(
                f"  公告第 {page} 页，累计 {len(rows_by_key)} 条，"
                f"总公告数 {total}"
            )
            if page * page_size >= total:
                break
            await asyncio.sleep(0.2)

    return await upsert_rows(
        db,
        Announcement,
        list(rows_by_key.values()),
        ["source", "source_url"],
    )
