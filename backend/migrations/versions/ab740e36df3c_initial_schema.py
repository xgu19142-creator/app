"""initial_schema

Revision ID: ab740e36df3c
Revises:
Create Date: 2026-05-20 14:22:01.527987

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision: str = 'ab740e36df3c'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 用 inspector 检查已有表，兼容旧版本通过 create_all 建表的存量数据库
    bind = op.get_bind()
    existing = set(inspect(bind).get_table_names())

    if 'bill_records' not in existing:
        op.create_table(
            'bill_records',
            sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('transaction_time', sa.DateTime(), nullable=False),
            sa.Column('month', sa.String(7), nullable=False),
            sa.Column('income_or_expense', sa.String(8), nullable=False),
            sa.Column('amount', sa.Float(), nullable=False),
            sa.Column('category', sa.String(64), nullable=True),
            sa.Column('counterparty', sa.String(255), nullable=True),
            sa.Column('product', sa.String(512), nullable=True),
            sa.Column('payment_method', sa.String(64), nullable=True),
            sa.Column('status', sa.String(32), nullable=True),
            sa.Column('order_id', sa.String(64), nullable=True),
            sa.Column('merchant_order_id', sa.String(64), nullable=True),
            sa.Column('note', sa.String(512), nullable=True),
            sa.Column('ai_category', sa.String(64), nullable=True),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index('ix_bill_records_transaction_time', 'bill_records', ['transaction_time'])
        op.create_index('ix_bill_records_month', 'bill_records', ['month'])
        op.create_index('ix_bill_records_order_id', 'bill_records', ['order_id'])
        # 部分唯一索引：order_id 非空时唯一，空值不参与约束
        op.create_index(
            'ix_bill_order_id_unique',
            'bill_records',
            ['order_id'],
            unique=True,
            sqlite_where=sa.text('order_id IS NOT NULL'),
        )

    if 'ai_insight_cache' not in existing:
        op.create_table(
            'ai_insight_cache',
            sa.Column('cache_key', sa.String(64), nullable=False),
            sa.Column('model', sa.String(64), nullable=False),
            sa.Column('content', sa.Text(), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint('cache_key'),
        )


def downgrade() -> None:
    op.drop_table('ai_insight_cache')
    op.drop_index('ix_bill_order_id_unique', table_name='bill_records')
    op.drop_index('ix_bill_records_order_id', table_name='bill_records')
    op.drop_index('ix_bill_records_month', table_name='bill_records')
    op.drop_index('ix_bill_records_transaction_time', table_name='bill_records')
    op.drop_table('bill_records')
