"""全市场历史 K 线回填（可断点续传）。

按最新快照里的证券清单，找出日线数量不足的股票，逐只从新浪拉历史日 K。
已满足 min-bars 的股票自动跳过；中断后重新运行会从缺口继续。

用法：
    python -m app.etl.history_backfill --limit 200      # 先补 200 只
    python -m app.etl.history_backfill                  # 补完剩余全部
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import date

from sqlalchemy import func, select

from app.db.models import DailyQuote, StockDailySnapshot
from app.db.session import SessionLocal, init_db
from app.etl.sina import fetch_and_store_kline
from app.etl.snapshot import build_snapshot_for_date


async def find_missing_symbols(
    db,
    latest: date,
    min_bars: int,
) -> list[str]:
    snapshot_symbols = list(
        (
            await db.scalars(
                select(StockDailySnapshot.symbol).where(
                    StockDailySnapshot.trade_date == latest
                )
            )
        ).all()
    )
    count_rows = (
        await db.execute(
            select(DailyQuote.symbol, func.count()).group_by(DailyQuote.symbol)
        )
    ).all()
    counts = {symbol: count for symbol, count in count_rows}
    return [
        symbol
        for symbol in snapshot_symbols
        if counts.get(symbol, 0) < min_bars
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="全市场历史 K 线回填")
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="本次最多补多少只，0 表示全部，默认 0",
    )
    parser.add_argument(
        "--history-days",
        type=int,
        default=120,
        help="每只股票拉多少交易日，默认 120",
    )
    parser.add_argument(
        "--min-bars",
        type=int,
        default=60,
        help="已有日线达到多少根就跳过，默认 60",
    )
    parser.add_argument(
        "--sleep",
        type=float,
        default=0.2,
        help="每只股票之间的间隔秒数，默认 0.2",
    )
    parser.add_argument(
        "--no-rebuild",
        action="store_true",
        help="补完后不重建快照",
    )
    return parser


async def main(args: argparse.Namespace) -> None:
    await init_db()
    async with SessionLocal() as db:
        latest = await db.scalar(
            select(func.max(StockDailySnapshot.trade_date))
        )
        if latest is None:
            print("没有可用快照，请先运行 --sina")
            return

        missing = await find_missing_symbols(db, latest, args.min_bars)
        if args.limit > 0:
            missing = missing[: args.limit]

        if not missing:
            print("所有股票的历史 K 线都已覆盖")
            return

        print(
            f"{latest} 待补 {len(missing)} 只，"
            f"每只 {args.history_days} 天，间隔 {args.sleep}s"
        )

        succeeded = 0
        failed: list[str] = []
        for index, symbol in enumerate(missing, start=1):
            try:
                count = await fetch_and_store_kline(
                    db,
                    symbol,
                    days=args.history_days,
                )
                if count == 0:
                    failed.append(symbol)
                    print(f"  [{index}/{len(missing)}] {symbol}: 无数据")
                else:
                    succeeded += 1
                    if index % 20 == 0 or index == len(missing):
                        print(
                            f"  [{index}/{len(missing)}] {symbol}: "
                            f"{count} 根，成功 {succeeded}"
                        )
            except Exception as exc:
                failed.append(symbol)
                print(f"  [{index}/{len(missing)}] {symbol}: 失败 {exc}")

            await asyncio.sleep(max(0.05, args.sleep))

        if not args.no_rebuild:
            print("重建最新快照...")
            await build_snapshot_for_date(
                db, latest, snapshot_source="sina"
            )

        print(
            f"回填完成：成功 {succeeded}，失败 {len(failed)}，"
            f"本次未完成 {max(0, len(missing) - succeeded - len(failed))}"
        )
        if failed:
            print("失败列表（下次运行会自动重试）：", ",".join(failed[:50]))


if __name__ == "__main__":
    try:
        asyncio.run(main(build_parser().parse_args()))
    except KeyboardInterrupt:
        print("回填已中断，下次运行会从缺口继续")
