from typing import Any

from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings


async def upsert_rows(
    db: AsyncSession,
    model: Any,
    rows: list[dict[str, Any]],
    conflict_columns: list[str],
    chunk_size: int = 500,
    update_columns: set[str] | None = None,
) -> int:
    """按业务主键幂等写入，兼容 SQLite 与 PostgreSQL。"""

    if not rows:
        return 0

    insert_fn = (
        postgresql_insert
        if settings.database_url.startswith("postgresql")
        else sqlite_insert
    )
    table_columns = {column.name for column in model.__table__.columns}
    if update_columns is None:
        effective_update_columns = table_columns - set(conflict_columns)
    else:
        effective_update_columns = update_columns & table_columns

    for start in range(0, len(rows), chunk_size):
        chunk = rows[start : start + chunk_size]
        statement = insert_fn(model).values(chunk)
        statement = statement.on_conflict_do_update(
            index_elements=conflict_columns,
            set_={
                column: getattr(statement.excluded, column)
                for column in effective_update_columns
            },
        )
        await db.execute(statement)
    await db.commit()
    return len(rows)
