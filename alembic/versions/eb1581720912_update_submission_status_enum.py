"""update submission status enum

Revision ID: eb1581720912
Revises: 77f81931e776
Create Date: 2026-05-25 17:19:44.667659

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'eb1581720912'
down_revision: Union[str, Sequence[str], None] = '77f81931e776'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
