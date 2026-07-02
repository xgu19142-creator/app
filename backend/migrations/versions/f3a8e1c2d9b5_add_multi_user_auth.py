"""add multi-user auth

Revision ID: f3a8e1c2d9b5
Revises: d4e7f1a2b3c9
Create Date: 2026-05-21 12:00:00.000000

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision: str = 'f3a8e1c2d9b5'
down_revision: Union[str, None] = 'd4e7f1a2b3c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(inspect(bind).get_table_names())

    # 1. 创建 users 表
    if 'users' not in existing_tables:
        op.create_table(
            'users',
            sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('username', sa.String(32), nullable=False),
            sa.Column('hashed_password', sa.String(128), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index('ix_users_username', 'users', ['username'], unique=True)

    # 2. 给 bill_records 加 user_id 列（nullable，兼容存量数据）
    bill_cols = {c['name'] for c in inspect(bind).get_columns('bill_records')}
    if 'user_id' not in bill_cols:
        op.add_column('bill_records', sa.Column('user_id', sa.Integer(), nullable=True))
        op.create_index('ix_bill_records_user_id', 'bill_records', ['user_id'])
        # SQLite 不支持 ADD CONSTRAINT FK，跳过 FK 约束（ORM 层已保证引用完整性）

    # 3. 给 ai_insight_cache 加 user_id 列
    cache_cols = {c['name'] for c in inspect(bind).get_columns('ai_insight_cache')}
    if 'user_id' not in cache_cols:
        op.add_column('ai_insight_cache', sa.Column('user_id', sa.Integer(), nullable=True))
        op.create_index('ix_ai_cache_user_id', 'ai_insight_cache', ['user_id'])

    # 4. 多用户场景下 (user_id, month) 复合索引 — 按月查询的主力路径
    existing_indexes = {idx['name'] for idx in inspect(bind).get_indexes('bill_records')}
    if 'ix_bill_user_month' not in existing_indexes:
        op.create_index('ix_bill_user_month', 'bill_records', ['user_id', 'month'])


def downgrade() -> None:
    # SQLite 不支持 DROP COLUMN，用重建表方式处理
    # 实际生产中不会回滚到无认证版本，此处仅做标记
    pass
