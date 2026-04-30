"""Calendar integration tables.

Revision ID: 006
Revises: 005
Create Date: 2026-04-27
"""

import sqlalchemy as sa
from alembic import op

revision = "006"
down_revision = "005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── connected_accounts ────────────────────────────────────────────────────
    op.create_table(
        "connected_accounts",
        sa.Column(
            "account_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("provider", sa.VARCHAR(20), nullable=False),
        sa.Column("provider_user_id", sa.VARCHAR(255), nullable=True),
        sa.Column("provider_email", sa.VARCHAR(255), nullable=True),
        sa.Column("access_token", sa.TEXT(), nullable=False),
        sa.Column("refresh_token", sa.TEXT(), nullable=True),
        sa.Column("token_expires_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("scopes", sa.TEXT(), nullable=True),
        sa.Column("is_active", sa.BOOLEAN(), nullable=False, server_default=sa.text("TRUE")),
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
            ["user_id"],
            ["users.user_id"],
            name="fk_connected_accounts_user_id",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "user_id", "provider", "provider_email",
            name="uq_connected_accounts",
        ),
    )
    op.create_index("ix_connected_accounts_user_id", "connected_accounts", ["user_id"])

    # ── calendar_events ───────────────────────────────────────────────────────
    op.create_table(
        "calendar_events",
        sa.Column(
            "event_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("external_event_id", sa.VARCHAR(500), nullable=False),
        sa.Column("platform", sa.VARCHAR(20), nullable=False),
        sa.Column("title", sa.VARCHAR(500), nullable=True),
        sa.Column("description", sa.TEXT(), nullable=True),
        sa.Column("start_time", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("end_time", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("meeting_link", sa.VARCHAR(1000), nullable=True),
        sa.Column("organizer_email", sa.VARCHAR(255), nullable=True),
        sa.Column("organizer_name", sa.VARCHAR(255), nullable=True),
        sa.Column("status", sa.VARCHAR(50), nullable=True),
        sa.Column(
            "is_completed", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")
        ),
        sa.Column(
            "processed", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")
        ),
        sa.Column("linked_meeting_id", sa.UUID(), nullable=True),
        sa.Column(
            "last_synced_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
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
            ["account_id"],
            ["connected_accounts.account_id"],
            name="fk_calendar_events_account_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.user_id"],
            name="fk_calendar_events_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["linked_meeting_id"],
            ["meetings.meeting_id"],
            name="fk_calendar_events_linked_meeting_id",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "account_id", "external_event_id",
            name="uq_calendar_events_external",
        ),
    )
    op.create_index("ix_calendar_events_user_id", "calendar_events", ["user_id"])
    op.create_index("ix_calendar_events_account_id", "calendar_events", ["account_id"])
    op.create_index("ix_calendar_events_start_time", "calendar_events", ["start_time"])
    op.create_index("ix_calendar_events_is_completed", "calendar_events", ["is_completed"])

    # ── calendar_participants ─────────────────────────────────────────────────
    op.create_table(
        "calendar_participants",
        sa.Column(
            "participant_id",
            sa.UUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("event_id", sa.UUID(), nullable=False),
        sa.Column("email", sa.VARCHAR(255), nullable=True),
        sa.Column("name", sa.VARCHAR(255), nullable=True),
        sa.Column("response_status", sa.VARCHAR(50), nullable=True),
        sa.Column(
            "is_organizer", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["calendar_events.event_id"],
            name="fk_calendar_participants_event_id",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_calendar_participants_event_id", "calendar_participants", ["event_id"])


def downgrade() -> None:
    op.drop_table("calendar_participants")
    op.drop_table("calendar_events")
    op.drop_table("connected_accounts")
