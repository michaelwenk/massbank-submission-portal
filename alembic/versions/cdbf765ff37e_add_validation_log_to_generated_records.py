"""add validation log to generated records

Revision ID: cdbf765ff37e
Revises: c06d6f4702aa
Create Date: 2026-05-29 19:36:36.034363

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'cdbf765ff37e'
down_revision: Union[str, Sequence[str], None] = 'c06d6f4702aa'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column(
        "generated_records",
        sa.Column("validation_log", sa.Text(), nullable=True),
    )


def downgrade():
    op.drop_column("generated_records", "validation_log")
