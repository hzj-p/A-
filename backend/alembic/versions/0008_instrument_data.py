"""add ETF, REIT and convertible bond snapshots

Revision ID: 0008_instrument_data
Revises: 0007_corporate_data
"""

from alembic import op
from app.db.models import (
    ConvertibleBondSnapshot,
    EtfSnapshot,
    ReitSnapshot,
)

revision = "0008_instrument_data"
down_revision = "0007_corporate_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    EtfSnapshot.__table__.create(bind=op.get_bind(), checkfirst=True)
    ReitSnapshot.__table__.create(bind=op.get_bind(), checkfirst=True)
    ConvertibleBondSnapshot.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    ConvertibleBondSnapshot.__table__.drop(
        bind=op.get_bind(), checkfirst=True
    )
    ReitSnapshot.__table__.drop(bind=op.get_bind(), checkfirst=True)
    EtfSnapshot.__table__.drop(bind=op.get_bind(), checkfirst=True)
