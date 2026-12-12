"""add research profile and derived metrics

Revision ID: 0004_research_fields
Revises: 0003_price_alerts
"""

import sqlalchemy as sa

from alembic import op

revision = "0004_research_fields"
down_revision = "0003_price_alerts"
branch_labels = None
depends_on = None


def _columns(table: str) -> set[str]:
    return {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns(table)
    }


def _indexes(table: str) -> set[str]:
    return {
        index["name"]
        for index in sa.inspect(op.get_bind()).get_indexes(table)
    }


def upgrade() -> None:
    security_columns = _columns("securities")
    for name, column in (
        (
            "industry_detail",
            sa.Column("industry_detail", sa.String(length=128), nullable=True),
        ),
        ("main_business", sa.Column("main_business", sa.Text(), nullable=True)),
        (
            "province",
            sa.Column("province", sa.String(length=32), nullable=True),
        ),
    ):
        if name not in security_columns:
            op.add_column("securities", column)
    if "ix_securities_industry" not in _indexes("securities"):
        op.create_index(
            "ix_securities_industry", "securities", ["industry"], unique=False
        )

    snapshot_columns = _columns("stock_daily_snapshot")
    for name, column in (
        ("industry", sa.Column("industry", sa.String(length=64), nullable=True)),
        ("ret_60d", sa.Column("ret_60d", sa.Numeric(10, 4), nullable=True)),
        ("amplitude", sa.Column("amplitude", sa.Numeric(10, 4), nullable=True)),
        (
            "volume_ratio",
            sa.Column("volume_ratio", sa.Numeric(10, 4), nullable=True),
        ),
        ("high_120d", sa.Column("high_120d", sa.Numeric(18, 4), nullable=True)),
        ("low_120d", sa.Column("low_120d", sa.Numeric(18, 4), nullable=True)),
        (
            "avg_amount_20d",
            sa.Column("avg_amount_20d", sa.Numeric(20, 2), nullable=True),
        ),
    ):
        if name not in snapshot_columns:
            op.add_column("stock_daily_snapshot", column)
    if "ix_stock_daily_snapshot_industry" not in _indexes(
        "stock_daily_snapshot"
    ):
        op.create_index(
            "ix_stock_daily_snapshot_industry",
            "stock_daily_snapshot",
            ["industry"],
            unique=False,
        )


def downgrade() -> None:
    if "ix_stock_daily_snapshot_industry" in _indexes(
        "stock_daily_snapshot"
    ):
        op.drop_index(
            "ix_stock_daily_snapshot_industry",
            table_name="stock_daily_snapshot",
        )
    snapshot_columns = _columns("stock_daily_snapshot")
    for column in (
        "avg_amount_20d",
        "low_120d",
        "high_120d",
        "volume_ratio",
        "amplitude",
        "ret_60d",
        "industry",
    ):
        if column in snapshot_columns:
            op.drop_column("stock_daily_snapshot", column)

    if "ix_securities_industry" in _indexes("securities"):
        op.drop_index("ix_securities_industry", table_name="securities")
    security_columns = _columns("securities")
    for column in ("province", "main_business", "industry_detail"):
        if column in security_columns:
            op.drop_column("securities", column)
