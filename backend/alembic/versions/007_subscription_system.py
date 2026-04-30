"""Subscription system — plans, subscriptions, usage tracking, rate limits.

Revision ID: 007
Revises: 006
Create Date: 2026-04-27
"""

import sqlalchemy as sa
from alembic import op

revision = "007"
down_revision = "006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── plans ─────────────────────────────────────────────────────────────────
    op.create_table(
        "plans",
        sa.Column("id", sa.VARCHAR(20), primary_key=True, nullable=False),
        sa.Column("display_name", sa.VARCHAR(50), nullable=False),
        sa.Column("price_monthly", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        sa.Column("price_annual", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        # Meeting limits (-1 = unlimited)
        sa.Column("meetings_per_month", sa.INTEGER(), nullable=False, server_default=sa.text("5")),
        sa.Column("max_audio_minutes", sa.INTEGER(), nullable=False, server_default=sa.text("30")),
        sa.Column("max_tasks_per_meeting", sa.INTEGER(), nullable=False, server_default=sa.text("10")),
        sa.Column("max_attendees", sa.INTEGER(), nullable=False, server_default=sa.text("5")),
        sa.Column("max_file_size_mb", sa.INTEGER(), nullable=False, server_default=sa.text("50")),
        sa.Column("storage_days", sa.INTEGER(), nullable=False, server_default=sa.text("7")),
        # Feature flags
        sa.Column("feature_email_followups", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_ai_summary", sa.BOOLEAN(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("feature_key_decisions", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_next_steps", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_custom_templates", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_api_access", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_export_pdf", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_export_docx", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_slack_integration", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_admin_dashboard", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_shared_workspace", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_sso", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_rbac", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("feature_audit_logs", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        # AI
        sa.Column("ai_model", sa.VARCHAR(20), nullable=False, server_default=sa.text("'gpt-4o-mini'")),
        sa.Column("ai_priority_queue", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        # Rate limits (-1 = unlimited)
        sa.Column("rate_limit_per_minute", sa.INTEGER(), nullable=False, server_default=sa.text("10")),
        sa.Column("rate_limit_per_hour", sa.INTEGER(), nullable=False, server_default=sa.text("50")),
        sa.Column("rate_limit_per_day", sa.INTEGER(), nullable=False, server_default=sa.text("100")),
        sa.Column("api_calls_per_month", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        sa.Column("concurrent_uploads", sa.INTEGER(), nullable=False, server_default=sa.text("1")),
        sa.Column("processing_timeout_mins", sa.INTEGER(), nullable=False, server_default=sa.text("5")),
        # Support / team
        sa.Column("support_level", sa.VARCHAR(20), nullable=False, server_default=sa.text("'community'")),
        sa.Column("is_team_plan", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("min_seats", sa.INTEGER(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── subscriptions ─────────────────────────────────────────────────────────
    op.create_table(
        "subscriptions",
        sa.Column("id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("plan_id", sa.VARCHAR(20), nullable=False),
        sa.Column("status", sa.VARCHAR(20), nullable=False, server_default=sa.text("'active'")),
        sa.Column("billing_cycle", sa.VARCHAR(20), nullable=False, server_default=sa.text("'mock'")),
        sa.Column("seats", sa.INTEGER(), nullable=False, server_default=sa.text("1")),
        sa.Column("current_period_start", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("current_period_end", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now() + INTERVAL '30 days'")),
        sa.Column("trial_ends_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("stripe_subscription_id", sa.VARCHAR(255), nullable=True),
        sa.Column("stripe_customer_id", sa.VARCHAR(255), nullable=True),
        sa.Column("stripe_price_id", sa.VARCHAR(255), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_subscriptions_user_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], name="fk_subscriptions_plan_id"),
    )
    op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])
    op.create_index("ix_subscriptions_status", "subscriptions", ["status"])

    # ── usage_records ─────────────────────────────────────────────────────────
    op.create_table(
        "usage_records",
        sa.Column("id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("subscription_id", sa.UUID(), nullable=False),
        sa.Column("period_start", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("period_end", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("meetings_used", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        sa.Column("audio_minutes_used", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        sa.Column("tasks_created", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        sa.Column("emails_sent", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        sa.Column("api_calls_used", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        sa.Column("storage_mb_used", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_usage_records_user_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_usage_records_subscription_id", ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "period_start", name="uq_usage_user_period"),
    )
    op.create_index("ix_usage_records_user_id", "usage_records", ["user_id"])
    op.create_index("ix_usage_records_period", "usage_records", ["user_id", "period_start"])

    # ── rate_limit_windows ────────────────────────────────────────────────────
    op.create_table(
        "rate_limit_windows",
        sa.Column("id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("window_type", sa.VARCHAR(10), nullable=False),
        sa.Column("endpoint", sa.VARCHAR(200), nullable=False, server_default=sa.text("''")),
        sa.Column("request_count", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
        sa.Column("window_start", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("window_end", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_rate_limit_windows_user_id", ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "window_type", "endpoint", "window_start", name="uq_rate_limit_window"),
    )
    op.create_index("ix_rate_limit_user_window", "rate_limit_windows", ["user_id", "window_type", "window_start"])

    # ── upgrade_events ────────────────────────────────────────────────────────
    op.create_table(
        "upgrade_events",
        sa.Column("id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("from_plan", sa.VARCHAR(20), nullable=False),
        sa.Column("to_plan", sa.VARCHAR(20), nullable=False),
        sa.Column("trigger_event", sa.VARCHAR(50), nullable=False, server_default=sa.text("'manual'")),
        sa.Column("converted", sa.BOOLEAN(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_upgrade_events_user_id", ondelete="CASCADE"),
    )
    op.create_index("ix_upgrade_events_user_id", "upgrade_events", ["user_id"])

    # ── seed plans ────────────────────────────────────────────────────────────
    op.execute("""
        INSERT INTO plans (
            id, display_name, price_monthly, price_annual,
            meetings_per_month, max_audio_minutes, max_tasks_per_meeting,
            max_attendees, max_file_size_mb, storage_days,
            feature_email_followups, feature_ai_summary, feature_key_decisions,
            feature_next_steps, feature_custom_templates, feature_api_access,
            feature_export_pdf, feature_export_docx, feature_slack_integration,
            feature_admin_dashboard, feature_shared_workspace, feature_sso,
            feature_rbac, feature_audit_logs,
            ai_model, ai_priority_queue,
            rate_limit_per_minute, rate_limit_per_hour, rate_limit_per_day,
            api_calls_per_month, concurrent_uploads, processing_timeout_mins,
            support_level, is_team_plan, min_seats
        ) VALUES
        ('free','Free',0,0, 5,30,10,5,50,7,
         FALSE,TRUE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,
         'gpt-4o-mini',FALSE, 10,50,100,0,1,5,'community',FALSE,1),
        ('pro','Pro',1900,15000, 30,120,50,20,500,90,
         TRUE,TRUE,TRUE,TRUE,FALSE,FALSE,TRUE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,
         'gpt-4o',FALSE, 30,200,1000,0,2,15,'email_48h',FALSE,1),
        ('max','Max',4900,39000, 100,240,-1,50,2000,365,
         TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,FALSE,FALSE,FALSE,FALSE,FALSE,
         'gpt-4o',FALSE, 60,500,5000,500,3,30,'email_24h',FALSE,1),
        ('teams','Teams',2900,23000, 50,240,-1,50,2000,730,
         TRUE,TRUE,TRUE,TRUE,TRUE,FALSE,TRUE,TRUE,TRUE,TRUE,TRUE,FALSE,TRUE,FALSE,
         'gpt-4o',FALSE, 100,2000,20000,2000,5,30,'priority_12h',TRUE,5),
        ('org','Enterprise',0,0, -1,-1,-1,-1,-1,-1,
         TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,TRUE,
         'gpt-4o',TRUE, -1,-1,-1,-1,10,60,'dedicated',TRUE,25)
    """)


def downgrade() -> None:
    op.drop_table("upgrade_events")
    op.drop_table("rate_limit_windows")
    op.drop_table("usage_records")
    op.drop_table("subscriptions")
    op.drop_table("plans")
