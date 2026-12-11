"""add dividend, unlock and pledge data

Revision ID: 0007_corporate_data
Revises: 0006_event_data
"""

import sqlalchemy as sa

from alembic import op
from app.db.models import DividendPlan, PledgeSnapshot, UnlockEvent

revision = "0007_corporate_data"
down_revision = "0006_event_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    DividendPlan.__table__.create(bind=op.get_bind(), checkfirst=True)
    UnlockEvent.__table__.create(bind=op.get_bind(), checkfirst=True)
    PledgeSnapshot.__table__.create(bind=op.get_bind(), checkfirst=True)

    op.add_column(
        "stock_daily_snapshot",
        sa.Column("dividend_yield", sa.Numeric(10, 4), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("pledge_ratio", sa.Numeric(10, 4), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("next_unlock_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("next_unlock_ratio", sa.Numeric(10, 4), nullable=True),
    )


def downgrade() -> None:
    for column in (
        "next_unlock_ratio",
        "next_unlock_date",
        "pledge_ratio",
        "dividend_yield",
    ):
        op.drop_column("stock_daily_snapshot", column)

    PledgeSnapshot.__table__.drop(bind=op.get_bind(), checkfirst=True)
    UnlockEvent.__table__.drop(bind=op.get_bind(), checkfirst=True)
    DividendPlan.__table__.drop(bind=op.get_bind(), checkfirst=True)
