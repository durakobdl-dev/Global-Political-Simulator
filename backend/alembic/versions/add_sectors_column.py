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
    """Add sectors JSON column to the countries table.

    ``server_default`` is dialect-aware: SQLite wants the literal '{}'
    while PostgreSQL (JSONB) needs the cast ``'{}'::jsonb`` — a bare
    ``DEFAULT {}`` is a syntax error there.
    """
    from alembic import op

    if op.get_bind().dialect.name == "postgresql":
        # sa.text renders verbatim (a plain string gets its quotes escaped
        # by the compiler and becomes an invalid JSON literal); the column
        # is a native ``json`` type, so cast to json, not jsonb.
        server_default = sa.text("'{}'::json")
    else:
        server_default = "{}"
    op.add_column(
        'countries',
        sa.Column('sectors', sa.JSON(), nullable=False,
                  server_default=server_default),
    )


def downgrade() -> None:
    """Remove sectors column from the countries table."""
    op.drop_column('countries', 'sectors')
