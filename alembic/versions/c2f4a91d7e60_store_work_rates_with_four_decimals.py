"""store work rates with four decimals

Revision ID: c2f4a91d7e60
Revises: 645ef13c2bb0
Create Date: 2026-12-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c2f4a91d7e60'
down_revision: Union[str, Sequence[str], None] = '645ef13c2bb0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = (('work_rates', 'rate'), ('daily_work_entries', 'applicable_rate'))


def upgrade() -> None:
    for table, column in COLUMNS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.alter_column(
                column,
                existing_type=sa.Numeric(precision=10, scale=2),
                type_=sa.Numeric(precision=12, scale=4),
                existing_nullable=False,
            )


def downgrade() -> None:
    """Rates with more than two decimals are rounded."""
    for table, column in COLUMNS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.alter_column(
                column,
                existing_type=sa.Numeric(precision=12, scale=4),
                type_=sa.Numeric(precision=10, scale=2),
                existing_nullable=False,
            )
