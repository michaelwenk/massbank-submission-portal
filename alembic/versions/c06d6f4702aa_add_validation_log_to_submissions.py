"""add validation log to submissions

Revision ID: c06d6f4702aa
Revises: eb1581720912
Create Date: 2026-05-29 19:25:28.905913

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c06d6f4702aa'
down_revision: Union[str, Sequence[str], None] = 'eb1581720912'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column(
        "submissions",
        sa.Column("validation_log", sa.Text(), nullable=True),
    )


def downgrade():
     op.drop_column("submissions", "validation_log")
