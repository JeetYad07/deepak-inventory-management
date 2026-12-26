"""cancel wrong payments

Revision ID: e5b83c06d1f7
Revises: d2a7f4c81e93
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e5b83c06d1f7'
down_revision: Union[str, Sequence[str], None] = 'd2a7f4c81e93'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FK = 'fk_worker_payments_cancelled_by_id_users'


def upgrade() -> None:
    with op.batch_alter_table('worker_payments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('cancelled_by_id', sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column('cancel_reason', sa.String(length=200), nullable=True))
        batch_op.create_foreign_key(FK, 'users', ['cancelled_by_id'], ['id'])


def downgrade() -> None:
    # Without these columns a cancelled payment would count as paid again
    cancelled = op.get_bind().scalar(sa.text('SELECT count(*) FROM worker_payments WHERE cancelled_at IS NOT NULL'))
    if cancelled:
        raise RuntimeError(f'{cancelled} cancelled payments would count again. Deal with them first.')
    with op.batch_alter_table('worker_payments', schema=None) as batch_op:
        batch_op.drop_constraint(FK, type_='foreignkey')
        batch_op.drop_column('cancel_reason')
        batch_op.drop_column('cancelled_by_id')
        batch_op.drop_column('cancelled_at')
