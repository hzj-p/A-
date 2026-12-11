"""baseline: 按当前 SQLAlchemy metadata 创建全部表。

现有数据库用 `alembic stamp head` 标记为已应用；
新数据库用 `alembic upgrade head` 建表。
"""

from alembic import op

from app.db import models  # noqa: F401
from app.db.base import Base

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
