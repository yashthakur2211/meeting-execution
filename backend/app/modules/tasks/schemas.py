"""Pydantic V2 schemas for the tasks module."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ── Confidence badge helper ────────────────────────────────────────────────────


def confidence_label(confidence: float | None) -> str:
    """Return a human-readable label for the confidence score."""
    if confidence is None:
        return "unknown"
    if confidence >= 0.9:
        return "high"
    if confidence >= 0.6:
        return "medium"
    if confidence >= 0.4:
        return "low"
    return "very_low"


# ── Task schemas ───────────────────────────────────────────────────────────────


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: uuid.UUID
    meeting_id: uuid.UUID
    description: str
    assignee_email: str | None
    assignee_user_id: uuid.UUID | None
    due_date: date | None
    confidence: float | None
    confidence_label: str | None = None
    owner_reason: str | None
    priority: str | None
    context: str | None
    task_type: str = "task"  # 'task' | 'follow_up'
    trigger_type: str | None = None  # 'date' | 'event'
    trigger_condition: str | None = None
    expected_outcome: str | None = None
    status: str
    is_overdue: bool
    proof_text: str | None = None
    proof_submitted_at: datetime | None = None
    created_at: datetime

    @classmethod
    def from_orm_with_label(cls, task) -> "TaskResponse":  # type: ignore[override]
        obj = cls.model_validate(task)
        obj.confidence_label = confidence_label(obj.confidence)
        return obj


class TaskUpdateRequest(BaseModel):
    """Organizer updates a task before approval."""

    description: str | None = Field(None, min_length=1, max_length=2000)
    assignee_email: str | None = None  # single or comma-separated emails
    due_date: date | None = None
    status: str | None = None

    @field_validator("assignee_email")
    @classmethod
    def validate_assignee_emails(cls, v: str | None) -> str | None:
        if not v:
            return None
        import re  # noqa: PLC0415

        pattern = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
        emails = [e.strip() for e in v.split(",") if e.strip()]
        if not emails:
            return None
        invalid = [e for e in emails if not pattern.match(e)]
        if invalid:
            raise ValueError(f"Invalid email address(es): {', '.join(invalid)}")
        return ",".join(emails)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str | None) -> str | None:
        if v is None:
            return v
        allowed = {
            "pending_approval",
            "needs_confirmation",
            "approved",
            "done",
            "done_pending_review",
            "blocked",
            "cancelled",
        }
        if v not in allowed:
            raise ValueError(f"Invalid status. Must be one of: {allowed}")
        return v


class TaskApproveAllRequest(BaseModel):
    """Request body for bulk-approve endpoint."""

    min_confidence: float = Field(
        default=0.6,
        ge=0.0,
        le=1.0,
        description="Only approve tasks with confidence >= this value.",
    )


class TaskApproveAllResponse(BaseModel):
    approved_count: int
    skipped_count: int


# ── Secure token schemas ───────────────────────────────────────────────────────


class SecureTokenStatusUpdate(BaseModel):
    """Body for PATCH /tasks/update (public, token-gated)."""

    status: str
    comment: str | None = Field(None, max_length=1000)
    proof_text: str | None = Field(None, max_length=5000)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        # 'active' is allowed so follow-up owners can reply "In Progress / Not yet"
        # 'done_pending_review' is used when follow-up owner submits proof
        allowed = {"done", "done_pending_review", "blocked", "cancelled", "active"}
        if v not in allowed:
            raise ValueError(f"Invalid status. Must be one of: {allowed}")
        return v


class TokenValidationResponse(BaseModel):
    """Returned by GET /tasks/update?token=... so the frontend can show task info."""

    task_id: uuid.UUID
    description: str
    assignee_email: str | None
    due_date: date | None
    current_status: str
    is_expired: bool
    is_revoked: bool
    task_type: str = "task"
    trigger_condition: str | None = None
    expected_outcome: str | None = None


# ── Task list response ─────────────────────────────────────────────────────────


class TaskListResponse(BaseModel):
    items: list[TaskResponse]
    total: int
    page: int
    page_size: int


# ── Task update history ────────────────────────────────────────────────────────


class TaskUpdateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    update_id: uuid.UUID
    task_id: uuid.UUID
    old_status: str | None
    new_status: str
    comment: str | None
    updated_by: str | None
    updated_at: datetime
