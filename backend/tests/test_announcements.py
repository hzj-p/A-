from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.db.models import Announcement, Security
from app.db.session import SessionLocal


async def _seed() -> None:
    async with SessionLocal() as db:
        if await db.get(Security, "600519.SH") is None:
            db.add(
                Security(
                    symbol="600519.SH",
                    code="600519",
                    name="贵州茅台",
                    market="SH",
                    board="主板",
                    status="listed",
                    is_st=False,
                )
            )
        items = [
            Announcement(
                symbol="600519.SH",
                title="关于回购公司股份的进展公告",
                announce_time=datetime(
                    2026, 12, 10, 10, 0, tzinfo=timezone.utc
                ),
                source="cninfo",
                source_url="https://static.cninfo.com.cn/test-ann-1.pdf",
            ),
            Announcement(
                symbol="000001.SZ",
                title="关于股东减持计划的公告",
                announce_time=datetime(
                    2026, 12, 9, 10, 0, tzinfo=timezone.utc
                ),
                source="cninfo",
                source_url="https://static.cninfo.com.cn/test-ann-2.pdf",
            ),
        ]
        for item in items:
            exists = await db.scalar(
                select(Announcement).where(
                    Announcement.source_url == item.source_url
                )
            )
            if exists is None:
                db.add(item)
        await db.commit()


@pytest.mark.asyncio
async def test_announcement_search(client):
    await _seed()

    result = await client.get(
        "/api/announcements/search", params={"q": "回购"}
    )
    assert result.status_code == 200
    body = result.json()
    assert body["total"] == 1
    assert body["items"][0]["symbol"] == "600519.SH"
    assert body["items"][0]["name"] == "贵州茅台"
    assert body["items"][0]["source_url"].endswith(".pdf")

    by_symbol = await client.get(
        "/api/announcements/search", params={"symbol": "000001"}
    )
    assert by_symbol.status_code == 200
    assert by_symbol.json()["total"] == 1
    assert by_symbol.json()["items"][0]["symbol"] == "000001.SZ"


@pytest.mark.asyncio
async def test_announcement_date_filter(client):
    result = await client.get(
        "/api/announcements/search",
        params={"start": "2026-12-10", "end": "2026-12-10"},
    )
    assert result.status_code == 200
    body = result.json()
    assert body["total"] == 1
    assert body["items"][0]["symbol"] == "600519.SH"
