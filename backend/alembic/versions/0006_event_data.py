"""add dragon tiger, block trades and shareholder counts

Revision ID: 0006_event_data
Revises: 0005_capital_data
"""

import sqlalchemy as sa

from alembic import op
from app.db.models import (
    BlockTrade,
    DragonTigerDetail,
    ShareholderCount,
)

revision = "0006_event_data"
down_revision = "0005_capital_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    DragonTigerDetail.__table__.create(bind=op.get_bind(), checkfirst=True)
    BlockTrade.__table__.create(bind=op.get_bind(), checkfirst=True)
    ShareholderCount.__table__.create(bind=op.get_bind(), checkfirst=True)

    op.add_column(
        "stock_daily_snapshot",
        sa.Column("holder_num", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("holder_num_change_ratio", sa.Numeric(10, 4), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("holder_num_date", sa.Date(), nullable=True),
    )


def downgrade() -> None:
    for column in (
        "holder_num_date",
        "holder_num_change_ratio",
        "holder_num",
    ):
        op.drop_column("stock_daily_snapshot", column)

    ShareholderCount.__table__.drop(bind=op.get_bind(), checkfirst=True)
    BlockTrade.__table__.drop(bind=op.get_bind(), checkfirst=True)
    DragonTigerDetail.__table__.drop(bind=op.get_bind(), checkfirst=True)
