"""add dragon tiger seats

Revision ID: 0010_dragon_tiger_seats
Revises: 0009_industry_fund_flow
"""

from alembic import op
from app.db.models import DragonTigerSeat

revision = "0010_dragon_tiger_seats"
down_revision = "0009_industry_fund_flow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    DragonTigerSeat.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    DragonTigerSeat.__table__.drop(bind=op.get_bind(), checkfirst=True)
