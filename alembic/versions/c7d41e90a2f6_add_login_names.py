"""add login names

Revision ID: c7d41e90a2f6
Revises: b5e92c71d0a4
Create Date: 2026-12-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c7d41e90a2f6'
down_revision: Union[str, Sequence[str], None] = 'b5e92c71d0a4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('username', sa.String(length=30), nullable=True))
        batch_op.alter_column('email', existing_type=sa.String(length=255), nullable=True)
        batch_op.create_index('ix_users_username', ['username'], unique=True)


def downgrade() -> None:
    # Emails were required before, so people without one get a placeholder
    op.execute("UPDATE users SET email = username || '@example.com' WHERE email IS NULL")
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_index('ix_users_username')
        batch_op.alter_column('email', existing_type=sa.String(length=255), nullable=False)
        batch_op.drop_column('username')
