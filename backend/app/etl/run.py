"""ETL 命令行入口。

用法：
    python -m app.etl.run --demo
    python -m app.etl.run --sina --limit 200 --history-days 120
    python -m app.etl.run --sync --start 2026-11-01 --end 2026-12-10
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import date, datetime, timedelta

from app.db.seed import seed_plans
from app.db.session import SessionLocal, init_db
from app.etl.announcements import sync_announcements
from app.etl.demo import seed_demo_data
from app.etl.financials import sync_financials
from app.etl.minute import sync_minute_symbols
from app.etl.sina import sync_sina
from app.etl.tushare import TushareClient, TushareError, sync_range


def default_report_date() -> str:
    today = date.today()
    if today.month >= 10:
        return f"{today.year}-09-30"
    if today.month >= 7:
        return f"{today.year}-06-30"
    if today.month >= 4:
        return f"{today.year}-03-31"
    return f"{today.year - 1}-12-31"


def parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="A股研究助手 ETL")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="灌入 mock 数据，验证数据库/榜单/K 线链路",
    )
    parser.add_argument(
        "--sina",
        action="store_true",
        help="从新浪公开接口拉取 A 股真实数据（无需 token，原型用）",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=200,
        help="--sina 拉取的证券数量，默认 200",
    )
    parser.add_argument(
        "--history-days",
        type=int,
        default=120,
        help="--sina 拉取的历史交易日数量，默认 120",
    )
    parser.add_argument(
        "--history-limit",
        type=int,
        default=200,
        help="--sina 为多少只股票预拉历史 K 线，默认 200；0 表示只拉最新快照",
    )
    parser.add_argument(
        "--include-bj",
        action="store_true",
        help="--sina 是否包含北交所，默认只拉沪深",
    )
    parser.add_argument(
        "--sync",
        action="store_true",
        help="从 Tushare 同步日线、估值并构建快照",
    )
    parser.add_argument(
        "--financials",
        action="store_true",
        help="从东方财富数据中心同步某个报告期的全市场财务数据",
    )
    parser.add_argument(
        "--report-date",
        default=default_report_date(),
        help="财报报告期 YYYY-MM-DD，默认最近一期",
    )
    parser.add_argument(
        "--announcements",
        action="store_true",
        help="从巨潮资讯同步公告元数据与原文链接",
    )
    parser.add_argument(
        "--announcement-days",
        type=int,
        default=7,
        help="公告回溯天数，默认 7",
    )
    parser.add_argument(
        "--announcement-max-pages",
        type=int,
        default=50,
        help="公告最多拉取页数，默认 50",
    )
    parser.add_argument(
        "--minute",
        action="store_true",
        help="按需拉取 1 分钟 K 线并写入 minute_quotes",
    )
    parser.add_argument(
        "--symbols",
        default=None,
        help="--minute 的证券列表，逗号分隔；不填则取市值前 N 只",
    )
    parser.add_argument(
        "--minute-days",
        type=int,
        default=5,
        help="分钟 K 线回溯交易日数量，默认 5（最多约 1200 根）",
    )
    parser.add_argument(
        "--minute-limit",
        type=int,
        default=20,
        help="未指定 --symbols 时取市值前多少只，默认 20",
    )
    parser.add_argument(
        "--start",
        default=(date.today() - timedelta(days=30)).isoformat(),
        help="开始日期 YYYY-MM-DD",
    )
    parser.add_argument(
        "--end",
        default=date.today().isoformat(),
        help="结束日期 YYYY-MM-DD",
    )
    parser.add_argument(
        "--token",
        default=None,
        help="临时覆盖 TUSHARE_TOKEN",
    )
    return parser


async def main(args: argparse.Namespace) -> None:
    await init_db()
    async with SessionLocal() as db:
        await seed_plans(db)

        if args.demo:
            counts = await seed_demo_data(db)
            print("已灌入 mock 数据：", counts)
            return

        if args.minute:
            symbols = None
            if args.symbols:
                symbols = [
                    item.strip().upper()
                    for item in args.symbols.split(",")
                    if item.strip()
                ]
            try:
                counts = await sync_minute_symbols(
                    db,
                    symbols=symbols,
                    days=args.minute_days,
                    limit=args.minute_limit,
                )
            except Exception as exc:
                print("分钟线同步失败：", exc)
                return
            print("分钟线同步完成：", counts)
            return

        if args.financials:
            try:
                counts = await sync_financials(db, args.report_date)
            except Exception as exc:
                print("财务同步失败：", exc)
                return
            print("财务同步完成：", counts)
            return

        if args.announcements:
            try:
                count = await sync_announcements(
                    db,
                    days=args.announcement_days,
                    max_pages=args.announcement_max_pages,
                )
            except Exception as exc:
                print("公告同步失败：", exc)
                return
            print(f"公告同步完成：{count} 条")
            return

        if args.sina:
            try:
                counts = await sync_sina(
                    db,
                    limit=args.limit,
                    history_days=args.history_days,
                    include_bj=args.include_bj,
                    history_limit=args.history_limit,
                )
            except Exception as exc:
                print("新浪同步失败：", exc)
                return
            print("新浪真实数据同步完成：", counts)
            return

        if not args.sync:
            print("请选择 --demo、--sina 或 --sync")
            return

        try:
            client = TushareClient(args.token)
        except TushareError as exc:
            print(exc)
            return

        start = parse_date(args.start)
        end = parse_date(args.end)
        print(f"开始同步 {start} ~ {end} ...")
        try:
            counts = await sync_range(db, client, start, end)
        except TushareError as exc:
            print("Tushare 同步失败：", exc)
            print("请检查账号积分与接口权限：https://tushare.pro/document/1?doc_id=108")
            return
        except Exception as exc:
            print("Tushare 同步异常：", exc)
            return
        print("同步完成：", counts)


if __name__ == "__main__":
    asyncio.run(main(build_parser().parse_args()))
