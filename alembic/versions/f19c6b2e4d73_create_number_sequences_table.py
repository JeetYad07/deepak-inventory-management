"""create number sequences table

Revision ID: f19c6b2e4d73
Revises: e7b3d05a8c14
Create Date: 2026-12-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f19c6b2e4d73'
down_revision: Union[str, Sequence[str], None] = 'e7b3d05a8c14'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'number_sequences',
        sa.Column('prefix', sa.String(length=10), nullable=False),
        sa.Column('year', sa.Integer(), autoincrement=False, nullable=False),
        sa.Column('last_value', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('prefix', 'year'),
    )


def downgrade() -> None:
    op.drop_table('number_sequences')
