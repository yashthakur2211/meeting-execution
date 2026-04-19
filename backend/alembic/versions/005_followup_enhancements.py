"""Add follow-up proof + scheduling columns to tasks.

Revision ID: 005
Revises: 004
Create Date: 2026-04-17

Changes:
  - tasks.proof_text            TEXT NULL
  - tasks.proof_submitted_at    TIMESTAMPTZ NULL
  - tasks.reminder_sent_at      TIMESTAMPTZ NULL
  - tasks.escalated_at          TIMESTAMPTZ NULL
"""

from alembic import op
import sqlalchemy as sa

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("proof_text", sa.Text(), nullable=True))
    op.add_column("tasks", sa.Column("proof_submitted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tasks", sa.Column("reminder_sent_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tasks", sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("tasks", "escalated_at")
    op.drop_column("tasks", "reminder_sent_at")
    op.drop_column("tasks", "proof_submitted_at")
    op.drop_column("tasks", "proof_text")
