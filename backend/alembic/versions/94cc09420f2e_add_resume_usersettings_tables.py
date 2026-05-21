"""Alembic script.py.mako template"""
"""add_resume_usersettings_tables

Revision ID: 94cc09420f2e
Revises: 001_init
Create Date: 2026-05-15 15:45:11.503950

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = '94cc09420f2e'
down_revision: Union[str, None] = '001_init'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 创建 resumes 表（先建，sessions 的外键依赖它）
    op.execute("""
        CREATE TABLE IF NOT EXISTS resumes (
            id VARCHAR(36) NOT NULL PRIMARY KEY,
            user_id VARCHAR(36) NOT NULL REFERENCES users(id),
            title VARCHAR(200) NOT NULL,
            file_id VARCHAR(36),
            raw_text TEXT,
            sections JSONB,
            parsed_data JSONB,
            score NUMERIC(5, 2),
            grade VARCHAR(5),
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            id VARCHAR(36) NOT NULL PRIMARY KEY,
            user_id VARCHAR(36) NOT NULL UNIQUE REFERENCES users(id),
            preferred_llm VARCHAR(50) NOT NULL DEFAULT 'deepseek',
            custom_api_key VARCHAR(500),
            custom_base_url VARCHAR(300),
            ui_language VARCHAR(20) NOT NULL DEFAULT 'zh-CN',
            theme VARCHAR(20) NOT NULL DEFAULT 'dark',
            notification_enabled BOOLEAN NOT NULL DEFAULT true,
            extra JSONB,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    # 给 sessions 新增字段（先加可空的，再回填，再设非空）
    op.add_column('sessions', sa.Column('resume_id', sa.String(36), nullable=True))
    op.add_column('sessions', sa.Column('session_type', sa.String(50), nullable=True))

    # 回填现有行的 session_type
    op.execute("UPDATE sessions SET session_type = 'standalone' WHERE session_type IS NULL")

    # 修改为非空（提供server_default）
    op.alter_column('sessions', 'session_type', nullable=False, server_default='standalone')

    # 添加外键
    op.create_foreign_key('fk_sessions_resume_id', 'sessions', 'resumes', ['resume_id'], ['id'])


def downgrade() -> None:
    op.drop_constraint('fk_sessions_resume_id', 'sessions', type_='foreignkey')
    op.drop_column('sessions', 'session_type')
    op.drop_column('sessions', 'resume_id')
    op.drop_table('user_settings')
    op.drop_table('resumes')
