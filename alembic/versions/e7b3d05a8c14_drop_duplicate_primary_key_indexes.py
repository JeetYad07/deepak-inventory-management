"""drop duplicate primary key indexes

Revision ID: e7b3d05a8c14
Revises: c2f4a91d7e60
Create Date: 2026-12-25

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'e7b3d05a8c14'
down_revision: Union[str, Sequence[str], None] = 'c2f4a91d7e60'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The primary key already indexes id, so ix_<table>_id only slowed down writes
TABLES = (
    'component_stock',
    'components',
    'daily_work_entries',
    'material_issue_items',
    'material_issues',
    'material_return_items',
    'material_returns',
    'packing_records',
    'processing_batches',
    'processing_outputs',
    'product_sizes',
    'production_batches',
    'products',
    'quality_records',
    'segregation_batches',
    'segregation_items',
    'stock_adjustments',
    'stock_transactions',
    'users',
    'work_rates',
    'work_types',
    'worker_payments',
    'workers',
)


def upgrade() -> None:
    for table in TABLES:
        op.drop_index(f'ix_{table}_id', table_name=table)


def downgrade() -> None:
    for table in TABLES:
        op.create_index(f'ix_{table}_id', table, ['id'], unique=False)
