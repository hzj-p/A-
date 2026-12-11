"""add price_alerts

Revision ID: 0003_price_alerts
Revises: 0002_index_quotes
"""

from alembic import op

from app.db.models import PriceAlert

revision = "0003_price_alerts"
down_revision = "0002_index_quotes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    PriceAlert.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    PriceAlert.__table__.drop(bind=op.get_bind(), checkfirst=True)
