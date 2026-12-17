"""add sectors JSON column to countries

Revision ID: add_sectors_column
Revises: add_pk_widen_to_string4
Create Date: 2026-12-17 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'add_sectors_column'
down_revision: Union[str, Sequence[str], None] = 'add_pk_widen_to_string4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add sectors JSON column to the countries table."""
    op.add_column(
        'countries',
        sa.Column('sectors', sa.JSON(), nullable=False, server_default='{}'),
    )


def downgrade() -> None:
    """Remove sectors column from the countries table."""
    op.drop_column('countries', 'sectors')
