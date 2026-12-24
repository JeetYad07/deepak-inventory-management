"""add recipes and piece weight

Revision ID: a83d5f07c9b1
Revises: f19c6b2e4d73
Create Date: 2026-12-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a83d5f07c9b1'
down_revision: Union[str, Sequence[str], None] = 'f19c6b2e4d73'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('product_sizes', sa.Column('piece_weight_grams', sa.Numeric(precision=10, scale=3), nullable=True))
    op.create_table(
        'recipe_items',
        sa.Column('product_size_id', sa.Uuid(), nullable=False),
        sa.Column('component_id', sa.Uuid(), nullable=False),
        sa.Column('quantity_per_piece', sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.CheckConstraint('quantity_per_piece > 0', name='chk_recipe_quantity_positive'),
        sa.ForeignKeyConstraint(['component_id'], ['components.id']),
        sa.ForeignKeyConstraint(['product_size_id'], ['product_sizes.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('product_size_id', 'component_id', name='uq_recipe_component'),
    )
    op.create_index('ix_recipe_items_component_id', 'recipe_items', ['component_id'], unique=False)


def downgrade() -> None:
    op.drop_table('recipe_items')
    with op.batch_alter_table('product_sizes', schema=None) as batch_op:
        batch_op.drop_column('piece_weight_grams')
