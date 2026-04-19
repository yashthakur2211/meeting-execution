"""Add email verification to users and email_verification_tokens table.

Revision ID: 004
Revises: 003
Create Date: 2026-04-16

Changes:
  - users.email_verified  BOOLEAN NOT NULL DEFAULT FALSE
  - email_verification_tokens table (new)
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add email_verified to users (existing rows default to FALSE)
    op.add_column(
        "users",
        sa.Column("email_verified", sa.Boolean(), nullable=False, server_default="FALSE"),
    )

    # New table for verification tokens
    op.create_table(
        "email_verification_tokens",
        sa.Column("token_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("token", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_email_verification_tokens_token", "email_verification_tokens", ["token"])


def downgrade() -> None:
    op.drop_table("email_verification_tokens")
    op.drop_column("users", "email_verified")
