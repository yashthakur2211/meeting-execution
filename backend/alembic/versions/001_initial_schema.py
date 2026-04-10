"""Initial schema — all 11 tables.

Revision ID: 001
Revises:
Create Date: 2026-04-01
"""

from alembic import op
import sqlalchemy as sa

# ── Revision identifiers ───────────────────────────────────────────────────────
revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── 1. users ───────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column(
            "user_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.VARCHAR(255), nullable=False),
        sa.Column("email", sa.VARCHAR(255), nullable=False),
        sa.Column("hashed_password", sa.TEXT(), nullable=True),
        sa.Column("role", sa.VARCHAR(50), nullable=False, server_default="member"),
        sa.Column("is_active", sa.BOOLEAN(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    # ── 2. meetings ────────────────────────────────────────────────────────────
    op.create_table(
        "meetings",
        sa.Column(
            "meeting_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("title", sa.VARCHAR(500), nullable=False),
        sa.Column("organizer_id", sa.UUID(), nullable=True),
        sa.Column("meeting_type", sa.VARCHAR(50), nullable=False, server_default="uploaded"),
        sa.Column("status", sa.VARCHAR(50), nullable=False, server_default="pending"),
        sa.Column("meeting_confidence_score", sa.NUMERIC(4, 3), nullable=True),
        sa.Column("invite_verified", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organizer_id"],
            ["users.user_id"],
            name="fk_meetings_organizer_id",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_meetings_organizer_id", "meetings", ["organizer_id"])
    op.create_index("ix_meetings_status", "meetings", ["status"])

    # ── 3. attendance ──────────────────────────────────────────────────────────
    op.create_table(
        "attendance",
        sa.Column(
            "attendance_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("meeting_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.VARCHAR(255), nullable=True),
        sa.Column("email", sa.VARCHAR(255), nullable=False),
        sa.Column("source", sa.VARCHAR(50), nullable=False, server_default="manual_entry"),
        sa.Column("attended", sa.BOOLEAN(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.meeting_id"],
            name="fk_attendance_meeting_id",
            ondelete="CASCADE",
        ),
    )
    # Composite index: meeting_id + email used in ownership resolution queries
    op.create_index(
        "ix_attendance_meeting_email",
        "attendance",
        ["meeting_id", "email"],
    )

    # ── 4. recordings ──────────────────────────────────────────────────────────
    op.create_table(
        "recordings",
        sa.Column(
            "recording_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("meeting_id", sa.UUID(), nullable=False),
        sa.Column("blob_url", sa.TEXT(), nullable=False),
        sa.Column("duration_seconds", sa.INTEGER(), nullable=True),
        sa.Column("format", sa.VARCHAR(20), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.meeting_id"],
            name="fk_recordings_meeting_id",
            ondelete="CASCADE",
        ),
        # One recording per meeting (1-to-1 for MVP)
        sa.UniqueConstraint("meeting_id", name="uq_recordings_meeting_id"),
    )

    # ── 5. transcript_segments ─────────────────────────────────────────────────
    op.create_table(
        "transcript_segments",
        sa.Column(
            "segment_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("meeting_id", sa.UUID(), nullable=False),
        sa.Column("speaker_label", sa.VARCHAR(50), nullable=False),
        sa.Column("text", sa.TEXT(), nullable=False),
        sa.Column("start_time", sa.NUMERIC(10, 3), nullable=True),
        sa.Column("end_time", sa.NUMERIC(10, 3), nullable=True),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.meeting_id"],
            name="fk_transcript_segments_meeting_id",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_transcript_segments_meeting_id",
        "transcript_segments",
        ["meeting_id"],
    )

    # ── 6. speaker_mapping ─────────────────────────────────────────────────────
    op.create_table(
        "speaker_mapping",
        sa.Column(
            "mapping_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("meeting_id", sa.UUID(), nullable=False),
        sa.Column("speaker_label", sa.VARCHAR(50), nullable=False),
        sa.Column("mapped_email", sa.VARCHAR(255), nullable=True),
        sa.Column("mapped_by", sa.VARCHAR(50), nullable=False, server_default="manual"),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.meeting_id"],
            name="fk_speaker_mapping_meeting_id",
            ondelete="CASCADE",
        ),
        # Each speaker label is unique per meeting
        sa.UniqueConstraint("meeting_id", "speaker_label", name="uq_speaker_mapping_meeting_label"),
    )
    op.create_index("ix_speaker_mapping_meeting_id", "speaker_mapping", ["meeting_id"])

    # ── 7. tasks ───────────────────────────────────────────────────────────────
    op.create_table(
        "tasks",
        sa.Column(
            "task_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("meeting_id", sa.UUID(), nullable=False),
        sa.Column("description", sa.TEXT(), nullable=False),
        sa.Column("assignee_email", sa.VARCHAR(255), nullable=True),
        sa.Column("assignee_user_id", sa.UUID(), nullable=True),
        sa.Column("due_date", sa.DATE(), nullable=True),
        sa.Column("confidence", sa.NUMERIC(4, 3), nullable=True),
        sa.Column("owner_reason", sa.VARCHAR(50), nullable=True),
        sa.Column("source_segment_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.VARCHAR(50), nullable=False, server_default="pending_approval"),
        sa.Column("is_overdue", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.meeting_id"],
            name="fk_tasks_meeting_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["assignee_user_id"],
            ["users.user_id"],
            name="fk_tasks_assignee_user_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["source_segment_id"],
            ["transcript_segments.segment_id"],
            name="fk_tasks_source_segment_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.user_id"],
            name="fk_tasks_created_by",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_tasks_meeting_id", "tasks", ["meeting_id"])
    op.create_index("ix_tasks_assignee_email", "tasks", ["assignee_email"])
    op.create_index("ix_tasks_status", "tasks", ["status"])
    # Partial index: only index non-null due_dates — used by the daily reminder cron
    op.create_index(
        "ix_tasks_due_date",
        "tasks",
        ["due_date"],
        postgresql_where=sa.text("due_date IS NOT NULL"),
    )

    # ── 8. task_updates ────────────────────────────────────────────────────────
    op.create_table(
        "task_updates",
        sa.Column(
            "update_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("task_id", sa.UUID(), nullable=False),
        sa.Column("old_status", sa.VARCHAR(50), nullable=True),
        sa.Column("new_status", sa.VARCHAR(50), nullable=False),
        sa.Column("comment", sa.TEXT(), nullable=True),
        sa.Column("updated_by", sa.VARCHAR(255), nullable=True),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.task_id"],
            name="fk_task_updates_task_id",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_task_updates_task_id", "task_updates", ["task_id"])

    # ── 9. secure_task_tokens ──────────────────────────────────────────────────
    op.create_table(
        "secure_task_tokens",
        sa.Column("token", sa.VARCHAR(64), primary_key=True, nullable=False),
        sa.Column("task_id", sa.UUID(), nullable=False),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("is_revoked", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.task_id"],
            name="fk_secure_task_tokens_task_id",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_secure_task_tokens_task_id", "secure_task_tokens", ["task_id"])
    # Index for cleanup job: DELETE FROM secure_task_tokens WHERE expires_at < now()
    op.create_index("ix_secure_task_tokens_expires_at", "secure_task_tokens", ["expires_at"])

    # ── 10. meeting_summaries ──────────────────────────────────────────────────
    op.create_table(
        "meeting_summaries",
        sa.Column(
            "summary_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("meeting_id", sa.UUID(), nullable=False),
        sa.Column("content", sa.TEXT(), nullable=False),
        sa.Column("generated_by", sa.VARCHAR(50), nullable=False, server_default="ai"),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.meeting_id"],
            name="fk_meeting_summaries_meeting_id",
            ondelete="CASCADE",
        ),
        # One summary per meeting
        sa.UniqueConstraint("meeting_id", name="uq_meeting_summaries_meeting_id"),
    )

    # ── 11. summary_shares ─────────────────────────────────────────────────────
    op.create_table(
        "summary_shares",
        sa.Column(
            "share_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("summary_id", sa.UUID(), nullable=False),
        sa.Column("email", sa.VARCHAR(255), nullable=False),
        sa.Column(
            "sent_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["summary_id"],
            ["meeting_summaries.summary_id"],
            name="fk_summary_shares_summary_id",
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    # Drop in reverse dependency order
    op.drop_table("summary_shares")
    op.drop_table("meeting_summaries")
    op.drop_table("secure_task_tokens")
    op.drop_table("task_updates")
    op.drop_table("tasks")
    op.drop_table("speaker_mapping")
    op.drop_table("transcript_segments")
    op.drop_table("recordings")
    op.drop_table("attendance")
    op.drop_table("meetings")
    op.drop_table("users")
