"""Pydantic schemas for subscription endpoints."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class PlanOut(BaseModel):
    id: str
    display_name: str
    price_monthly: int
    price_annual: int
    meetings_per_month: int
    max_audio_minutes: int
    max_tasks_per_meeting: int
    max_attendees: int
    max_file_size_mb: int
    storage_days: int
    feature_email_followups: bool
    feature_ai_summary: bool
    feature_key_decisions: bool
    feature_next_steps: bool
    feature_custom_templates: bool
    feature_api_access: bool
    feature_export_pdf: bool
    feature_export_docx: bool
    feature_slack_integration: bool
    feature_admin_dashboard: bool
    feature_shared_workspace: bool
    feature_sso: bool
    feature_rbac: bool
    feature_audit_logs: bool
    ai_model: str
    ai_priority_queue: bool
    rate_limit_per_minute: int
    rate_limit_per_hour: int
    rate_limit_per_day: int
    api_calls_per_month: int
    concurrent_uploads: int
    processing_timeout_mins: int
    support_level: str
    is_team_plan: bool
    min_seats: int

    model_config = {"from_attributes": True}


class SubscriptionOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    plan_id: str
    status: str
    billing_cycle: str
    seats: int
    current_period_start: datetime
    current_period_end: datetime
    trial_ends_at: datetime | None = None
    cancelled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UsageSummaryOut(BaseModel):
    meetings_used: int
    meetings_limit: int
    audio_minutes_used: int
    audio_minutes_limit: int
    tasks_created: int
    tasks_limit: int
    emails_sent: int
    api_calls_used: int
    api_calls_limit: int
    storage_mb_used: int
    period_start: datetime
    period_end: datetime


class CurrentSubscriptionOut(BaseModel):
    subscription: SubscriptionOut
    plan: PlanOut
    usage: UsageSummaryOut


class UpgradeRequest(BaseModel):
    plan_id: str
    billing_cycle: str = "mock"


class FeatureCheckRequest(BaseModel):
    feature: str


class FeatureCheckOut(BaseModel):
    feature: str
    allowed: bool
    plan_id: str
