"""init

Revision ID: 001_init
Revises: 
Create Date: 2026-05-15 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001_init'
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    # 模拟自动生成的数据库建表脚本
    pass

def downgrade() -> None:
    pass
