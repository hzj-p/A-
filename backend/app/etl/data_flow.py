"""常驻数据流调度器。

交易时段定时刷新全市场盘中快照；收盘后构建日终快照；
定时同步公告，按周同步财务。适合长期挂着跑，保持数据流动。

用法：
    python -m app.etl.data_flow --once --force
    python -m app.etl.data_flow --spot-interval 300
"""

from __future__ import annotations

import argparse
import asyncio
import logging
from datetime import date, datetime, timedelta, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from sqlalchemy import text

from app.core.cache import cache_delete
from app.core.config import settings
from app.db.session import SessionLocal, engine, init_db
from app.etl.announcements import sync_announcements
from app.etl.capital import sync_capital
from app.etl.corporate import sync_corporate
from app.etl.events import sync_events
from app.etl.financials import sync_financials
from app.etl.industry import sync_industry_profile
from app.etl.industry_flow import sync_industry_flow
from app.etl.instruments import sync_instruments
from app.etl.minute_poll import is_trading_day, is_trading_time, now_china
from app.etl.sina import sync_realtime_quotes, sync_sina
from app.etl.snapshot import (
    build_snapshot_for_date,
    carry_forward_daily_basic,
    refresh_snapshot_intraday,
)
from app.services.ops import (
    get_data_health,
    notify_ops,
    record_batch_finish,
    record_batch_start,
)

CHINA_TZ = timezone(timedelta(hours=8))
LOCK_KEY = 918273645
logger = logging.getLogger("data_flow")


def default_report_date() -> str:
    today = now_china().date()
    if today.month >= 10:
        return f"{today.year}-09-30"
    if today.month >= 7:
        return f"{today.year}-06-30"
    if today.month >= 4:
        return f"{today.year}-03-31"
    return f"{today.year - 1}-12-31"


def setup_logger(log_file: str) -> None:
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"
    )
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    path = Path(log_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        path,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)


async def _rollback(db) -> None:
    if db is None:
        return
    try:
        await db.rollback()
    except Exception:
        logger.exception("回滚事务失败")


def _job_rows(result) -> int:
    if isinstance(result, int):
        return result
    if not isinstance(result, dict):
        return 0
    return sum(
        value for value in result.values() if isinstance(value, int)
    )


async def run_job(
    name: str,
    awaitable,
    db=None,
    timeout: float = 300,
    dataset: str | None = None,
) -> bool:
    started = datetime.now(CHINA_TZ)
    batch_id = await record_batch_start(dataset or name)
    try:
        result = await asyncio.wait_for(awaitable, timeout=timeout)
        logger.info(
            "%s 完成，用时 %.1fs：%s",
            name,
            (datetime.now(CHINA_TZ) - started).total_seconds(),
            result,
        )
        await record_batch_finish(
            batch_id, "success", rows=_job_rows(result)
        )
        for prefix in ("market:", "stock:", "announcements:", "instrument:"):
            await cache_delete(prefix)
        return True
    except TimeoutError:
        logger.error("%s 超时（%.0fs），等待下一轮", name, timeout)
        await _rollback(db)
        await record_batch_finish(
            batch_id, "failed", error=f"timeout {timeout:.0f}s"
        )
        await notify_ops(
            "error",
            f"{name} 超时",
            f"任务超过 {timeout:.0f} 秒未完成",
            {"job": name, "timeout": timeout},
        )
        return False
    except Exception as exc:
        logger.exception("%s 失败", name)
        await _rollback(db)
        await record_batch_finish(
            batch_id, "failed", error=repr(exc)
        )
        await notify_ops(
            "error",
            f"{name} 失败",
            repr(exc),
            {"job": name},
        )
        return False


async def health_check(db) -> str:
    health = await get_data_health(db)
    if health["status"] == "error":
        await notify_ops(
            "error",
            "数据健康检查异常",
            "核心数据集缺失或严重延迟",
            {
                "datasets": [
                    item
                    for item in health["datasets"]
                    if item["status"] == "error"
                ]
            },
        )
    return health["status"]


async def refresh_spot(
    db,
    *,
    build_snapshot: bool,
) -> dict:
    """刷新全市场最新价，并把价量回写进当日快照。

    当天第一次刷新要先把快照建出来；之后只做价量回写。
    """

    counts = await sync_realtime_quotes(db)
    if not counts.get("trade_date"):
        return counts
    quote_date = date.fromisoformat(counts["trade_date"])
    if build_snapshot:
        counts["basics_carry"] = await carry_forward_daily_basic(
            db, quote_date
        )
        counts["snapshot"] = await build_snapshot_for_date(db, quote_date)
    counts["snapshot_refresh"] = await refresh_snapshot_intraday(
        db, quote_date
    )
    return counts


async def main(args: argparse.Namespace) -> None:
    setup_logger(args.log_file)
    await init_db()

    eod_clock = datetime.strptime(args.eod_time, "%H:%M").time()
    capital_clock = datetime.strptime(args.capital_time, "%H:%M").time()
    events_clock = datetime.strptime(args.events_time, "%H:%M").time()
    corporate_clock = datetime.strptime(
        args.corporate_time, "%H:%M"
    ).time()
    instruments_clock = datetime.strptime(
        args.instruments_time, "%H:%M"
    ).time()
    industry_flow_clock = datetime.strptime(
        args.industry_flow_time, "%H:%M"
    ).time()
    last_spot_at: datetime | None = None
    last_snapshot_date: date | None = None
    last_eod_date: date | None = None
    last_announcement_at: datetime | None = None
    last_financials_at: datetime | None = None
    last_industry_at: datetime | None = None
    last_capital_date: date | None = None
    last_events_date: date | None = None
    last_corporate_date: date | None = None
    last_instruments_date: date | None = None
    last_industry_flow_date: date | None = None
    last_health_at: datetime | None = None
    lock_conn = None

    if settings.database_url.startswith("postgresql"):
        lock_conn = await engine.connect()
        locked = await lock_conn.scalar(
            text("SELECT pg_try_advisory_lock(:key)"), {"key": LOCK_KEY}
        )
        if not locked:
            logger.error("已有 data_flow 实例在运行，当前进程退出")
            await lock_conn.close()
            return
        logger.info("已获取 data_flow 运行锁")

    try:
        while True:
            current = now_china()
            async with SessionLocal() as db:
                trading_day = await is_trading_day(db, current.date())

                in_trading = args.force or (
                    trading_day and is_trading_time(current)
                )
                if in_trading and (
                    last_spot_at is None
                    or (current - last_spot_at).total_seconds()
                    >= args.spot_interval
                ):
                    build_snapshot = last_snapshot_date != current.date()
                    ok = await run_job(
                        "盘中全市场快照",
                        refresh_spot(
                            db,
                            build_snapshot=build_snapshot,
                        ),
                        db=db,
                        timeout=240,
                    )
                    if ok and build_snapshot:
                        last_snapshot_date = current.date()
                    last_spot_at = current

                eod_at = datetime.combine(
                    current.date(), eod_clock, tzinfo=CHINA_TZ
                )
                if (
                    (args.force or (trading_day and current >= eod_at))
                    and last_eod_date != current.date()
                ):
                    ok = await run_job(
                        "日终快照",
                        sync_sina(
                            db,
                            limit=args.limit,
                            history_limit=0,
                            build_snapshot=True,
                        ),
                        db=db,
                        timeout=300,
                    )
                    if ok:
                        last_eod_date = current.date()
                        last_snapshot_date = current.date()

                if (
                    args.capital
                    and trading_day
                    and current.time() >= capital_clock
                    and last_capital_date != current.date()
                ):
                    ok = await run_job(
                        "资金面同步",
                        sync_capital(db),
                        db=db,
                        timeout=900,
                    )
                    if ok:
                        last_capital_date = current.date()

                if (
                    args.events
                    and trading_day
                    and current.time() >= events_clock
                    and last_events_date != current.date()
                ):
                    ok = await run_job(
                        "事件数据同步",
                        sync_events(db),
                        db=db,
                        timeout=900,
                    )
                    if ok:
                        last_events_date = current.date()

                if (
                    args.corporate
                    and trading_day
                    and current.time() >= corporate_clock
                    and last_corporate_date != current.date()
                ):
                    ok = await run_job(
                        "公司行动同步",
                        sync_corporate(db),
                        db=db,
                        timeout=900,
                    )
                    if ok:
                        last_corporate_date = current.date()

                if (
                    args.instruments
                    and trading_day
                    and current.time() >= instruments_clock
                    and last_instruments_date != current.date()
                ):
                    ok = await run_job(
                        "ETF/REITs/可转债同步",
                        sync_instruments(db),
                        db=db,
                        timeout=900,
                    )
                    if ok:
                        last_instruments_date = current.date()

                if (
                    args.industry_flow
                    and trading_day
                    and current.time() >= industry_flow_clock
                    and last_industry_flow_date != current.date()
                ):
                    ok = await run_job(
                        "行业资金流同步",
                        sync_industry_flow(db),
                        db=db,
                        timeout=300,
                    )
                    if ok:
                        last_industry_flow_date = current.date()

                if (
                    last_health_at is None
                    or (current - last_health_at).total_seconds()
                    >= args.health_interval * 60
                ):
                    await run_job(
                        "数据健康检查",
                        health_check(db),
                        db=db,
                        timeout=120,
                    )
                    last_health_at = current

                if (
                    last_announcement_at is None
                    or (current - last_announcement_at).total_seconds()
                    >= args.announcement_interval * 60
                ):
                    await run_job(
                        "公告同步",
                        sync_announcements(
                            db,
                            days=args.announcement_days,
                            max_pages=args.announcement_max_pages,
                        ),
                        db=db,
                        timeout=600,
                    )
                    last_announcement_at = current

                if (
                    args.financials
                    and current.weekday() == 0
                    and current.hour >= 10
                    and (
                        last_financials_at is None
                        or (current - last_financials_at).total_seconds()
                        >= 7 * 24 * 3600
                    )
                ):
                    await run_job(
                        "财务同步",
                        sync_financials(db, default_report_date()),
                        db=db,
                        timeout=3600,
                    )
                    last_financials_at = current

                if (
                    args.industry
                    and current.weekday() == 0
                    and current.hour >= 9
                    and (
                        last_industry_at is None
                        or (current - last_industry_at).total_seconds()
                        >= args.industry_interval * 60
                    )
                ):
                    await run_job(
                        "行业画像同步",
                        sync_industry_profile(db),
                        db=db,
                        timeout=900,
                    )
                    last_industry_at = current

            if args.once:
                return
            await asyncio.sleep(max(10, args.poll_interval))
    finally:
        if lock_conn is not None:
            await lock_conn.execute(
                text("SELECT pg_advisory_unlock(:key)"), {"key": LOCK_KEY}
            )
            await lock_conn.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="常驻数据流调度器")
    parser.add_argument("--limit", type=int, default=6000)
    parser.add_argument("--spot-interval", type=int, default=60)
    parser.add_argument("--poll-interval", type=int, default=30)
    parser.add_argument("--eod-time", default="15:10")
    parser.add_argument("--capital-time", default="19:00")
    parser.add_argument("--events-time", default="19:30")
    parser.add_argument("--corporate-time", default="19:40")
    parser.add_argument("--instruments-time", default="19:50")
    parser.add_argument("--industry-flow-time", default="20:00")
    parser.add_argument("--health-interval", type=int, default=30)
    parser.add_argument("--announcement-interval", type=int, default=360)
    parser.add_argument("--announcement-days", type=int, default=2)
    parser.add_argument("--announcement-max-pages", type=int, default=20)
    parser.add_argument("--industry-interval", type=int, default=7 * 24 * 60)
    parser.add_argument("--no-industry", dest="industry", action="store_false")
    parser.add_argument("--no-financials", dest="financials", action="store_false")
    parser.add_argument("--no-capital", dest="capital", action="store_false")
    parser.add_argument("--no-events", dest="events", action="store_false")
    parser.add_argument("--no-corporate", dest="corporate", action="store_false")
    parser.add_argument(
        "--no-instruments", dest="instruments", action="store_false"
    )
    parser.add_argument(
        "--no-industry-flow", dest="industry_flow", action="store_false"
    )
    parser.set_defaults(
        financials=True,
        industry=True,
        capital=True,
        events=True,
        corporate=True,
        instruments=True,
        industry_flow=True,
    )
    parser.add_argument("--log-file", default="data_flow.log")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--force", action="store_true")
    return parser


if __name__ == "__main__":
    try:
        asyncio.run(main(build_parser().parse_args()))
    except KeyboardInterrupt:
        logger.info("data_flow 已停止")
