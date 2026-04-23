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


async def get_dashboard_stats(db: AsyncSession, user_id: uuid.UUID) -> dict:
    from sqlalchemy import and_, case  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415

    DONE = ("done", "done_pending_review")

    task_row = (await db.execute(
        select(
            func.count(Task.task_id).label("total"),
            func.count(case((Task.status.in_(DONE), 1), else_=None)).label("completed"),
            func.count(case((Task.task_type == "follow_up", 1), else_=None)).label("followups"),
            func.count(case(
                (and_(Task.task_type == "follow_up", Task.status.in_(DONE)), 1), else_=None
            )).label("followups_done"),
            func.count(case(
                (and_(Task.is_overdue.is_(True), Task.status.not_in(DONE)), 1), else_=None
            )).label("overdue"),
            func.count(case((Task.status == "blocked", 1), else_=None)).label("blocked"),
        )
        .select_from(Task)
        .join(Meeting, Task.meeting_id == Meeting.meeting_id)
        .where(Meeting.organizer_id == user_id, Task.status != "pending_approval")
    )).one()

    per_mtg = (await db.execute(
        select(
            Meeting.meeting_id,
            func.count(Task.task_id).label("total"),
            func.count(case((Task.status.in_(DONE), 1), else_=None)).label("done"),
        )
        .select_from(Meeting)
        .outerjoin(
            Task,
            and_(Task.meeting_id == Meeting.meeting_id, Task.status != "pending_approval"),
        )
        .where(Meeting.organizer_id == user_id)
        .group_by(Meeting.meeting_id)
    )).all()

    ratios = [r.done / r.total for r in per_mtg if r.total > 0]
    avg = round(sum(ratios) / len(ratios) * 100, 1) if ratios else 0.0

    return {
        "total_tasks": task_row.total,
        "tasks_completed": task_row.completed,
        "followup_tasks": task_row.followups,
        "followup_completed": task_row.followups_done,
        "overdue_tasks": task_row.overdue,
        "blocked_tasks": task_row.blocked,
        "avg_completion_ratio": avg,
    }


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
