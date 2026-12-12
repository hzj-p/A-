"""PostgreSQL/SQLite 备份与保留策略。

用法：
    python -m app.ops.backup
    python -m app.ops.backup --keep-days 14
"""

from __future__ import annotations

import argparse
import asyncio
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import settings
from app.services.ops import notify_ops


def _pg_dump_binary() -> str:
    if shutil.which(settings.pg_dump_bin):
        return settings.pg_dump_bin
    candidates = (
        r"D:\software\PostgreSQL\pgsql\bin\pg_dump.exe",
        "/usr/bin/pg_dump",
        "/usr/local/bin/pg_dump",
    )
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return settings.pg_dump_bin


def _backup_postgres(target: Path, keep_days: int) -> None:
    url = make_url(settings.database_url)
    command = [
        _pg_dump_binary(),
        "-h",
        url.host or "127.0.0.1",
        "-p",
        str(url.port or 5432),
        "-U",
        url.username or "postgres",
        "-Fc",
        "-f",
        str(target),
        url.database or "astock",
    ]
    env = os.environ.copy()
    if url.password:
        env["PGPASSWORD"] = url.password
    subprocess.run(command, check=True, env=env)
    _cleanup(target.parent, keep_days)


def _backup_sqlite(target: Path, keep_days: int) -> None:
    url = make_url(settings.database_url)
    source = Path(url.database or "./dev.db")
    if not source.exists():
        raise FileNotFoundError(f"找不到 SQLite 文件: {source}")
    shutil.copy2(source, target.with_suffix(".db"))
    _cleanup(target.parent, keep_days)


def _cleanup(directory: Path, keep_days: int) -> None:
    cutoff = datetime.now().timestamp() - keep_days * 86400
    for item in directory.glob("*"):
        if item.is_file() and item.stat().st_mtime < cutoff:
            item.unlink(missing_ok=True)


async def main() -> None:
    parser = argparse.ArgumentParser(description="备份数据库")
    parser.add_argument("--dir", default=settings.backup_dir)
    parser.add_argument("--keep-days", type=int, default=settings.backup_keep_days)
    args = parser.parse_args()

    directory = Path(args.dir)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    is_postgres = settings.database_url.startswith("postgresql")

    try:
        if is_postgres:
            target = directory / f"astock_{stamp}.dump"
            await asyncio.to_thread(
                _backup_postgres, target, args.keep_days
            )
        else:
            target = directory / f"astock_{stamp}"
            await asyncio.to_thread(
                _backup_sqlite, target, args.keep_days
            )
        print(f"backup ok: {target}")
    except Exception as exc:
        await notify_ops(
            "error",
            "数据库备份失败",
            repr(exc),
            {"backup_dir": str(directory)},
        )
        raise


if __name__ == "__main__":
    asyncio.run(main())
