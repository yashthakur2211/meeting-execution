"""Subscription ORM models: Plan, Subscription, UsageRecord, RateLimitWindow, UpgradeEvent."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[str] = mapped_column(String(20), primary_key=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(50), nullable=False)
    price_monthly: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    price_annual: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))

    meetings_per_month: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("5"))
    max_audio_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("30"))
    max_tasks_per_meeting: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("10"))
    max_attendees: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("5"))
    max_file_size_mb: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("50"))
    storage_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("7"))

    feature_email_followups: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_ai_summary: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    feature_key_decisions: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_next_steps: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_custom_templates: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_api_access: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_export_pdf: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_export_docx: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_slack_integration: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_admin_dashboard: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_shared_workspace: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_sso: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_rbac: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    feature_audit_logs: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))

    ai_model: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'gpt-4o-mini'"))
    ai_priority_queue: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))

    rate_limit_per_minute: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("10"))
    rate_limit_per_hour: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("50"))
    rate_limit_per_day: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("100"))
    api_calls_per_month: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    concurrent_uploads: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    processing_timeout_mins: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("5"))

    support_level: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'community'"))
    is_team_plan: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    min_seats: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    plan_id: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    billing_cycle: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'mock'"))
    seats: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now() + INTERVAL '30 days'"))
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stripe_price_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))


class UsageRecord(Base):
    __tablename__ = "usage_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    subscription_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    meetings_used: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    audio_minutes_used: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    tasks_created: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    emails_sent: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    api_calls_used: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    storage_mb_used: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))


class RateLimitWindow(Base):
    __tablename__ = "rate_limit_windows"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    window_type: Mapped[str] = mapped_column(String(10), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(200), nullable=False, server_default=text("''"))
    request_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))


class UpgradeEvent(Base):
    __tablename__ = "upgrade_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    from_plan: Mapped[str] = mapped_column(String(20), nullable=False)
    to_plan: Mapped[str] = mapped_column(String(20), nullable=False)
    trigger_event: Mapped[str] = mapped_column(String(50), nullable=False, server_default=text("'manual'"))
    converted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
