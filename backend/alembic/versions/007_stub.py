"""Stub revision — re-aligns DB that had 007 recorded with no matching file.

Revision ID: 007
Revises: 006
Create Date: 2026-04-30
"""

from alembic import op  # noqa: F401

revision = "007"
down_revision = "006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
