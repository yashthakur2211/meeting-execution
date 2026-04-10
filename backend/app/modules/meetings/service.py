"""Meetings business logic."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import MeetingStatus
from app.core.exceptions import ForbiddenError, NotFoundError
from app.modules.meetings.models import Meeting
from app.modules.meetings.schemas import CreateMeetingRequest


async def create_meeting(
    db: AsyncSession,
    payload: CreateMeetingRequest,
    organizer_id: uuid.UUID,
) -> Meeting:
    """Create a new meeting owned by *organizer_id*."""
    meeting = Meeting(
        title=payload.title,
        organizer_id=organizer_id,
        meeting_type=payload.meeting_type.value,
        status=MeetingStatus.PENDING.value,
    )
    db.add(meeting)
    await db.flush()
    await db.refresh(meeting)
    return meeting


async def get_meeting_or_404(db: AsyncSession, meeting_id: uuid.UUID) -> Meeting:
    result = await db.execute(select(Meeting).where(Meeting.meeting_id == meeting_id))
    meeting = result.scalar_one_or_none()
    if meeting is None:
        raise NotFoundError(f"Meeting {meeting_id} not found.")
    return meeting


async def assert_owner(meeting: Meeting, user_id: uuid.UUID) -> None:
    """Raise ForbiddenError if *user_id* is not the meeting organizer."""
    if meeting.organizer_id != user_id:
        raise ForbiddenError("Only the meeting organiser can perform this action.")


async def set_status(
    db: AsyncSession,
    meeting: Meeting,
    status: MeetingStatus,
) -> Meeting:
    meeting.status = status.value
    await db.flush()
    await db.refresh(meeting)
    return meeting


async def list_meetings(
    db: AsyncSession,
    organizer_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Meeting], int]:
    """Return paginated meetings for *organizer_id* and the total count."""
    base_query = select(Meeting).where(Meeting.organizer_id == organizer_id)
    total_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total: int = total_result.scalar_one()

    rows = await db.execute(
        base_query.order_by(Meeting.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(rows.scalars().all()), total
