"""add reserves_usd column to countries (budget surplus, вариант А)

Revision ID: add_reserves_column
Revises: add_sectors_column
Create Date: 2026-12-17 01:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'add_reserves_column'
down_revision: Union[str, Sequence[str], None] = 'add_sectors_column'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add reserves_usd FLOAT column to the countries table."""
    op.add_column(
        'countries',
        sa.Column('reserves_usd', sa.Float(), server_default='0.0',
                  nullable=False),
    )


def downgrade() -> None:
    """Remove reserves_usd column from the countries table."""
    op.drop_column('countries', 'reserves_usd')
