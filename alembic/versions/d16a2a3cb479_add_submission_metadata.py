"""Add submission metadata entered in the upload form.

Revision ID: d16a2a3cb479
Revises: b8d4e2f3a5c6
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d16a2a3cb479"
down_revision: Union[str, Sequence[str], None] = "b8d4e2f3a5c6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for name in ("copyright", "publication", "project", "submission_notes"):
        op.add_column("submissions", sa.Column(name, sa.Text(), nullable=True))


def downgrade() -> None:
    for name in ("submission_notes", "project", "publication", "copyright"):
        op.drop_column("submissions", name)
