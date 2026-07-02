"""add month to ai_insight_cache

Revision ID: d4e7f1a2b3c9
Revises: ab740e36df3c
Create Date: 2026-05-21 00:00:00.000000

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision: str = 'd4e7f1a2b3c9'
down_revision: Union[str, None] = 'ab740e36df3c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {c["name"] for c in inspect(bind).get_columns("ai_insight_cache")}
    if "month" not in columns:
        op.add_column("ai_insight_cache", sa.Column("month", sa.String(7), nullable=True))
        op.create_index("ix_ai_cache_month", "ai_insight_cache", ["month"])


def downgrade() -> None:
    op.drop_index("ix_ai_cache_month", table_name="ai_insight_cache")
    op.drop_column("ai_insight_cache", "month")
