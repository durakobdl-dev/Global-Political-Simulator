"""add fronts table (military phase: one war line per at-war pair)

Revision ID: add_fronts_table
Revises: add_reserves_column
Create Date: 2026-12-17 02:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'add_fronts_table'
down_revision: Union[str, Sequence[str], None] = 'add_reserves_column'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'fronts',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('att_id', sa.String(length=4), nullable=False),
        sa.Column('def_id', sa.String(length=4), nullable=False),
        sa.Column('progress', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('started_day', sa.Integer(), server_default='0', nullable=False),
        sa.Column('last_battle_day', sa.Integer(), server_default='0', nullable=False),
        sa.Column('stall_days', sa.Integer(), server_default='0', nullable=False),
        sa.ForeignKeyConstraint(['att_id'], ['countries.id']),
        sa.ForeignKeyConstraint(['def_id'], ['countries.id']),
    )
    op.create_index('ix_fronts_att_id', 'fronts', ['att_id'])
    op.create_index('ix_fronts_def_id', 'fronts', ['def_id'])


def downgrade() -> None:
    op.drop_index('ix_fronts_def_id', table_name='fronts')
    op.drop_index('ix_fronts_att_id', table_name='fronts')
    op.drop_table('fronts')
