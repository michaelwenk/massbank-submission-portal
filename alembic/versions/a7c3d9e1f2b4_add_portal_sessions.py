"""add portal_sessions (server-side login sessions, encrypted tokens)

Revision ID: a7c3d9e1f2b4
Revises: 17093d65cc7f
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a7c3d9e1f2b4"
down_revision: Union[str, Sequence[str], None] = "17093d65cc7f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "portal_sessions",
        sa.Column("id_hash", sa.String(length=64), primary_key=True),
        sa.Column("github_username", sa.String(length=255), nullable=False),
        sa.Column("encrypted_token", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_portal_sessions_github_username", "portal_sessions", ["github_username"])
    op.create_index("ix_portal_sessions_expires_at", "portal_sessions", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_portal_sessions_expires_at", table_name="portal_sessions")
    op.drop_index("ix_portal_sessions_github_username", table_name="portal_sessions")
    op.drop_table("portal_sessions")
