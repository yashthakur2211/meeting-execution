"""Tests for scheduled Celery tasks (Phase 8).

All tests use the in-memory SQLite test DB and call the async core functions
directly — no real Celery worker needed.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import MeetingStatus, TaskStatus
from app.jobs.scheduled_tasks import (_do_auto_complete, _do_cleanup_tokens,
                                      _do_mark_overdue)
from app.modules.meetings.models import Meeting
from app.modules.tasks.models import SecureTaskToken, Task

# Note: tests pass db_session directly so no real Celery/AsyncSessionLocal needed


# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest_asyncio.fixture
async def active_meeting(db_session: AsyncSession) -> Meeting:
    m = Meeting(
        meeting_id=uuid.uuid4(),
        title="Active Meeting",
        status=MeetingStatus.ACTIVE.value,
    )
    db_session.add(m)
    await db_session.flush()
    return m


def _task(
    meeting_id: uuid.UUID,
    status: str,
    due_days_from_today: int | None = None,
    is_overdue: bool = False,
) -> Task:
    due = None
    if due_days_from_today is not None:
        due = date.today() + timedelta(days=due_days_from_today)
    return Task(
        task_id=uuid.uuid4(),
        meeting_id=meeting_id,
        description="Some task",
        assignee_email="user@example.com",
        status=status,
        due_date=due,
        is_overdue=is_overdue,
        confidence=0.8,
    )


# ── mark_overdue_tasks ─────────────────────────────────────────────────────────


class TestMarkOverdueTasks:
    async def test_marks_past_due_active_tasks(
        self, db_session: AsyncSession, active_meeting: Meeting
    ):
        overdue = _task(
            active_meeting.meeting_id, TaskStatus.ACTIVE.value, due_days_from_today=-1
        )
        db_session.add(overdue)
        await db_session.flush()

        result = await _do_mark_overdue(db=db_session)
        assert result["marked_overdue"] >= 1

        await db_session.refresh(overdue)
        assert overdue.is_overdue is True

    async def test_does_not_mark_future_tasks(
        self, db_session: AsyncSession, active_meeting: Meeting
    ):
        future = _task(
            active_meeting.meeting_id, TaskStatus.ACTIVE.value, due_days_from_today=5
        )
        future.is_overdue = False
        db_session.add(future)
        await db_session.flush()

        await _do_mark_overdue(db=db_session)

        await db_session.refresh(future)
        assert future.is_overdue is False

    async def test_does_not_remark_already_overdue(
        self, db_session: AsyncSession, active_meeting: Meeting
    ):
        already = _task(
            active_meeting.meeting_id,
            TaskStatus.ACTIVE.value,
            due_days_from_today=-2,
            is_overdue=True,
        )
        db_session.add(already)
        await db_session.flush()

        result = await _do_mark_overdue(db=db_session)
        assert result["marked_overdue"] == 0

    async def test_does_not_mark_done_tasks(
        self, db_session: AsyncSession, active_meeting: Meeting
    ):
        done = _task(
            active_meeting.meeting_id, TaskStatus.DONE.value, due_days_from_today=-1
        )
        db_session.add(done)
        await db_session.flush()

        await _do_mark_overdue(db=db_session)
        await db_session.refresh(done)
        assert done.is_overdue is False


# ── auto_complete_meetings ─────────────────────────────────────────────────────


class TestAutoCompleteMeetings:
    async def test_completes_meeting_when_all_tasks_done(
        self, db_session: AsyncSession, active_meeting: Meeting
    ):
        for _ in range(3):
            t = _task(active_meeting.meeting_id, TaskStatus.DONE.value)
            db_session.add(t)
        await db_session.flush()

        result = await _do_auto_complete(db=db_session)
        assert result["auto_completed"] >= 1

        await db_session.refresh(active_meeting)
        assert active_meeting.status == MeetingStatus.COMPLETED.value

    async def test_completes_when_mix_of_done_and_cancelled(
        self, db_session: AsyncSession
    ):
        m = Meeting(
            meeting_id=uuid.uuid4(), title="Mixed", status=MeetingStatus.ACTIVE.value
        )
        db_session.add(m)
        for status in [TaskStatus.DONE.value, TaskStatus.CANCELLED.value]:
            db_session.add(_task(m.meeting_id, status))
        await db_session.flush()

        result = await _do_auto_complete(db=db_session)
        assert result["auto_completed"] >= 1
        await db_session.refresh(m)
        assert m.status == MeetingStatus.COMPLETED.value

    async def test_does_not_complete_when_open_tasks_remain(
        self, db_session: AsyncSession
    ):
        m = Meeting(
            meeting_id=uuid.uuid4(),
            title="Open Tasks",
            status=MeetingStatus.ACTIVE.value,
        )
        db_session.add(m)
        db_session.add(_task(m.meeting_id, TaskStatus.DONE.value))
        db_session.add(_task(m.meeting_id, TaskStatus.ACTIVE.value))
        await db_session.flush()

        await _do_auto_complete(db=db_session)
        await db_session.refresh(m)
        assert m.status == MeetingStatus.ACTIVE.value

    async def test_does_not_complete_meeting_with_no_tasks(
        self, db_session: AsyncSession
    ):
        m = Meeting(
            meeting_id=uuid.uuid4(), title="No Tasks", status=MeetingStatus.ACTIVE.value
        )
        db_session.add(m)
        await db_session.flush()

        await _do_auto_complete(db=db_session)
        await db_session.refresh(m)
        assert m.status == MeetingStatus.ACTIVE.value


# ── cleanup_expired_tokens ─────────────────────────────────────────────────────


class TestCleanupExpiredTokens:
    @pytest_asyncio.fixture
    async def task_for_tokens(
        self, db_session: AsyncSession, active_meeting: Meeting
    ) -> Task:
        t = _task(active_meeting.meeting_id, TaskStatus.ACTIVE.value)
        db_session.add(t)
        await db_session.flush()
        return t

    async def test_deletes_expired_tokens(
        self, db_session: AsyncSession, task_for_tokens: Task
    ):
        expired = SecureTaskToken(
            token="expired-token-abc",
            task_id=task_for_tokens.task_id,
            expires_at=datetime.now(timezone.utc) - timedelta(days=1),
            is_revoked=False,
        )
        db_session.add(expired)
        await db_session.flush()

        result = await _do_cleanup_tokens(db=db_session)
        assert result["tokens_deleted"] >= 1

    async def test_deletes_revoked_tokens(
        self, db_session: AsyncSession, task_for_tokens: Task
    ):
        revoked = SecureTaskToken(
            token="revoked-token-xyz",
            task_id=task_for_tokens.task_id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            is_revoked=True,
        )
        db_session.add(revoked)
        await db_session.flush()

        result = await _do_cleanup_tokens(db=db_session)
        assert result["tokens_deleted"] >= 1

    async def test_keeps_valid_tokens(
        self, db_session: AsyncSession, task_for_tokens: Task
    ):
        from sqlalchemy import select  # noqa: PLC0415

        valid = SecureTaskToken(
            token="valid-token-123",
            task_id=task_for_tokens.task_id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            is_revoked=False,
        )
        db_session.add(valid)
        await db_session.flush()

        await _do_cleanup_tokens(db=db_session)

        result = await db_session.execute(
            select(SecureTaskToken).where(SecureTaskToken.token == "valid-token-123")
        )
        assert result.scalar_one_or_none() is not None
