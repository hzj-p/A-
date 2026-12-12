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


def _columns(table: str) -> set[str]:
    return {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns(table)
    }


def upgrade() -> None:
    DividendPlan.__table__.create(bind=op.get_bind(), checkfirst=True)
    UnlockEvent.__table__.create(bind=op.get_bind(), checkfirst=True)
    PledgeSnapshot.__table__.create(bind=op.get_bind(), checkfirst=True)

    existing = _columns("stock_daily_snapshot")
    for name, column in (
        (
            "dividend_yield",
            sa.Column("dividend_yield", sa.Numeric(10, 4), nullable=True),
        ),
        (
            "pledge_ratio",
            sa.Column("pledge_ratio", sa.Numeric(10, 4), nullable=True),
        ),
        (
            "next_unlock_date",
            sa.Column("next_unlock_date", sa.Date(), nullable=True),
        ),
        (
            "next_unlock_ratio",
            sa.Column("next_unlock_ratio", sa.Numeric(10, 4), nullable=True),
        ),
    ):
        if name not in existing:
            op.add_column("stock_daily_snapshot", column)


def downgrade() -> None:
    existing = _columns("stock_daily_snapshot")
    for column in (
        "next_unlock_ratio",
        "next_unlock_date",
        "pledge_ratio",
        "dividend_yield",
    ):
        if column in existing:
            op.drop_column("stock_daily_snapshot", column)

    PledgeSnapshot.__table__.drop(bind=op.get_bind(), checkfirst=True)
    UnlockEvent.__table__.drop(bind=op.get_bind(), checkfirst=True)
    DividendPlan.__table__.drop(bind=op.get_bind(), checkfirst=True)
