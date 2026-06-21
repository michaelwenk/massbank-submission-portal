"""add instrument and chromatography metadata

Revision ID: 1040dd206c72
Revises: cdbf765ff37e
Create Date: 2026-06-02 14:12:37.630239

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1040dd206c72'
down_revision: Union[str, Sequence[str], None] = 'cdbf765ff37e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column("submissions", sa.Column("instrument_type", sa.String(length=255), nullable=True))
    op.add_column("submissions", sa.Column("instrument_name", sa.String(length=255), nullable=True))
    op.add_column("submissions", sa.Column("ionization_method", sa.String(length=255), nullable=True))
    op.add_column("submissions", sa.Column("fragmentation_mode", sa.String(length=255), nullable=True))

    op.add_column("submissions", sa.Column("column_name", sa.Text(), nullable=True))
    op.add_column("submissions", sa.Column("flow_gradient", sa.Text(), nullable=True))
    op.add_column("submissions", sa.Column("flow_rate", sa.String(length=255), nullable=True))
    op.add_column("submissions", sa.Column("solvent_a", sa.Text(), nullable=True))
    op.add_column("submissions", sa.Column("solvent_b", sa.Text(), nullable=True))
    


def downgrade() :
    op.drop_column("submissions", "solvent_b")
    op.drop_column("submissions", "solvent_a")
    op.drop_column("submissions", "flow_rate")
    op.drop_column("submissions", "flow_gradient")
    op.drop_column("submissions", "column_name")

    op.drop_column("submissions", "fragmentation_mode")
    op.drop_column("submissions", "ionization_method")
    op.drop_column("submissions", "instrument_name")
    op.drop_column("submissions", "instrument_type")