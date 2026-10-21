"""submissions.status: plain text instead of an outdated enum

The first migration created `status` as a Postgres enum with the original
status names. The code now stores newer names (validation_passed, ...) as plain
text, and the enum-update migration (eb1581720912) is empty, so on a fresh
database every new submission failed. Development databases were changed by
hand. This makes every database match the code; on databases where `status`
is already text it changes nothing.

Revision ID: b8d4e2f3a5c6
Revises: a7c3d9e1f2b4
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b8d4e2f3a5c6"
down_revision: Union[str, Sequence[str], None] = "a7c3d9e1f2b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE submissions ALTER COLUMN status TYPE VARCHAR(50) USING status::text")
    op.execute("DROP TYPE IF EXISTS submission_status")


def downgrade() -> None:
    # Not reversible: the current status names don't fit the old enum.
    pass
