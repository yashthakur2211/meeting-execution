"""Pydantic V2 schemas for meeting endpoints."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_validator

from app.common.enums import MeetingStatus, MeetingType


class CreateMeetingRequest(BaseModel):
    title: str
    meeting_type: MeetingType = MeetingType.UPLOADED

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Meeting title must not be blank.")
        return v.strip()


class MeetingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    meeting_id: uuid.UUID
    title: str
    organizer_id: uuid.UUID | None
    meeting_type: MeetingType
    status: MeetingStatus
    meeting_confidence_score: Decimal | None
    invite_verified: bool
    created_at: datetime


class MeetingStatusResponse(BaseModel):
    """Lightweight polling response — used by the frontend stepper."""

    meeting_id: uuid.UUID
    status: MeetingStatus
    progress_percentage: int   # 0-100, derived from status


class MeetingListResponse(BaseModel):
    items: list[MeetingResponse]
    total: int
    page: int
    page_size: int


# ── Status → progress mapping (used by status endpoint) ──────────────────────
_STATUS_PROGRESS: dict[str, int] = {
    MeetingStatus.PENDING.value: 0,
    MeetingStatus.PROCESSING.value: 25,
    MeetingStatus.NEEDS_SPEAKER_MAPPING.value: 50,
    MeetingStatus.NEEDS_CONFIRMATION.value: 60,
    MeetingStatus.NEEDS_REVIEW.value: 75,
    MeetingStatus.ACTIVE.value: 90,
    MeetingStatus.COMPLETED.value: 100,
    MeetingStatus.PROCESSING_FAILED.value: 0,
    MeetingStatus.CANCELLED.value: 0,
}


def status_to_progress(status: str) -> int:
    return _STATUS_PROGRESS.get(status, 0)


class DispatchOptions(BaseModel):
    send_tasks: bool = True
    send_followups: bool = False
    send_summary: bool = False
    send_report: bool = False


class RecentMeetingStat(BaseModel):
    meeting_id: str
    title: str
    status: str
    date: str
    task_count: int
    done_count: int


class DashboardStatsResponse(BaseModel):
    total_tasks: int
    tasks_completed: int
    followup_tasks: int
    followup_completed: int
    overdue_tasks: int
    blocked_tasks: int
    avg_completion_ratio: float
    total_meetings: int = 0
    weekly_meetings: list[int] = [0, 0, 0, 0, 0, 0, 0]
    recent_meetings: list[RecentMeetingStat] = []
