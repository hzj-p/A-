"""add industry fund flow

Revision ID: 0009_industry_fund_flow
Revises: 0008_instrument_data
"""

from alembic import op
from app.db.models import IndustryFundFlow

revision = "0009_industry_fund_flow"
down_revision = "0008_instrument_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    IndustryFundFlow.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    IndustryFundFlow.__table__.drop(bind=op.get_bind(), checkfirst=True)
