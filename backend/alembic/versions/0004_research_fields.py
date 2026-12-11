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


def upgrade() -> None:
    op.add_column(
        "securities",
        sa.Column("industry_detail", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "securities", sa.Column("main_business", sa.Text(), nullable=True)
    )
    op.add_column(
        "securities", sa.Column("province", sa.String(length=32), nullable=True)
    )
    op.create_index(
        "ix_securities_industry", "securities", ["industry"], unique=False
    )

    op.add_column(
        "stock_daily_snapshot",
        sa.Column("industry", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("ret_60d", sa.Numeric(10, 4), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("amplitude", sa.Numeric(10, 4), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("volume_ratio", sa.Numeric(10, 4), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("high_120d", sa.Numeric(18, 4), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("low_120d", sa.Numeric(18, 4), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("avg_amount_20d", sa.Numeric(20, 2), nullable=True),
    )
    op.create_index(
        "ix_stock_daily_snapshot_industry",
        "stock_daily_snapshot",
        ["industry"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_stock_daily_snapshot_industry",
        table_name="stock_daily_snapshot",
    )
    for column in (
        "avg_amount_20d",
        "low_120d",
        "high_120d",
        "volume_ratio",
        "amplitude",
        "ret_60d",
        "industry",
    ):
        op.drop_column("stock_daily_snapshot", column)

    op.drop_index("ix_securities_industry", table_name="securities")
    for column in ("province", "main_business", "industry_detail"):
        op.drop_column("securities", column)
