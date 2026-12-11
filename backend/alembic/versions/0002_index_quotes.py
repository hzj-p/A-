"""add index_quotes

Revision ID: 0002_index_quotes
Revises: 0001_baseline
"""

from alembic import op

from app.db.models import IndexQuote

revision = "0002_index_quotes"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    IndexQuote.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    IndexQuote.__table__.drop(bind=op.get_bind(), checkfirst=True)
