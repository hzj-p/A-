"""add margin, northbound flows and snapshot capital fields

Revision ID: 0005_capital_data
Revises: 0004_research_fields
"""

import sqlalchemy as sa

from alembic import op
from app.db.models import MarginDetail, NorthboundFlow, NorthboundHolding

revision = "0005_capital_data"
down_revision = "0004_research_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    MarginDetail.__table__.create(bind=op.get_bind(), checkfirst=True)
    NorthboundFlow.__table__.create(bind=op.get_bind(), checkfirst=True)
    NorthboundHolding.__table__.create(bind=op.get_bind(), checkfirst=True)

    op.add_column(
        "stock_daily_snapshot",
        sa.Column("margin_balance", sa.Numeric(20, 2), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("margin_net_buy", sa.Numeric(20, 2), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("margin_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("northbound_hold_market_cap", sa.Numeric(20, 2), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("northbound_hold_ratio", sa.Numeric(10, 4), nullable=True),
    )
    op.add_column(
        "stock_daily_snapshot",
        sa.Column("northbound_date", sa.Date(), nullable=True),
    )


def downgrade() -> None:
    for column in (
        "northbound_date",
        "northbound_hold_ratio",
        "northbound_hold_market_cap",
        "margin_date",
        "margin_net_buy",
        "margin_balance",
    ):
        op.drop_column("stock_daily_snapshot", column)

    NorthboundHolding.__table__.drop(bind=op.get_bind(), checkfirst=True)
    NorthboundFlow.__table__.drop(bind=op.get_bind(), checkfirst=True)
    MarginDetail.__table__.drop(bind=op.get_bind(), checkfirst=True)
