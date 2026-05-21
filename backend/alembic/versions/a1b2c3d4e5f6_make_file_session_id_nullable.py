"""make file.session_id nullable

Revision ID: a1b2c3d4e5f6
Revises: 94cc09420f2e
Create Date: 2026-05-15
"""
from alembic import op

revision = 'a1b2c3d4e5f6'
down_revision = '94cc09420f2e'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE files ALTER COLUMN session_id DROP NOT NULL")


def downgrade():
    op.execute("ALTER TABLE files ALTER COLUMN session_id SET NOT NULL")
