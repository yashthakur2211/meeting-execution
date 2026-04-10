"""Add insights tables and task priority/context columns.

Revision ID: 002
Revises: 001
Create Date: 2026-04-09

Changes:
  - tasks table: add priority (VARCHAR 10), context (TEXT)
  - New table: meeting_decisions
  - New table: meeting_follow_ups
  - New table: meeting_risks
"""

from alembic import op
import sqlalchemy as sa

# ── Revision identifiers ───────────────────────────────────────────────────────
revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Extend tasks table ─────────────────────────────────────────────────────
    op.add_column("tasks", sa.Column("priority", sa.VARCHAR(10), nullable=True))
    op.add_column("tasks", sa.Column("context", sa.TEXT(), nullable=True))

    # ── meeting_decisions ──────────────────────────────────────────────────────
    op.create_table(
        "meeting_decisions",
        sa.Column(
            "decision_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "meeting_id",
            sa.UUID(),
            sa.ForeignKey("meetings.meeting_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("decision", sa.TEXT(), nullable=False),
        sa.Column("context", sa.TEXT(), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_meeting_decisions_meeting_id",
        "meeting_decisions",
        ["meeting_id"],
    )

    # ── meeting_follow_ups ─────────────────────────────────────────────────────
    op.create_table(
        "meeting_follow_ups",
        sa.Column(
            "follow_up_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "meeting_id",
            sa.UUID(),
            sa.ForeignKey("meetings.meeting_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("item", sa.TEXT(), nullable=False),
        sa.Column("owner", sa.TEXT(), nullable=True),
        sa.Column("due_date", sa.DATE(), nullable=True),
        sa.Column("due_label", sa.TEXT(), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_meeting_follow_ups_meeting_id",
        "meeting_follow_ups",
        ["meeting_id"],
    )

    # ── meeting_risks ──────────────────────────────────────────────────────────
    op.create_table(
        "meeting_risks",
        sa.Column(
            "risk_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "meeting_id",
            sa.UUID(),
            sa.ForeignKey("meetings.meeting_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("issue", sa.TEXT(), nullable=False),
        sa.Column("impact", sa.TEXT(), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_meeting_risks_meeting_id",
        "meeting_risks",
        ["meeting_id"],
    )


def downgrade() -> None:
    op.drop_table("meeting_risks")
    op.drop_table("meeting_follow_ups")
    op.drop_table("meeting_decisions")
    op.drop_column("tasks", "context")
    op.drop_column("tasks", "priority")
