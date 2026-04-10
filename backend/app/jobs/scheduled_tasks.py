"""Celery Beat scheduled tasks.

All tasks are idempotent — safe to re-run on overlap or after a crash.

The async _do_* functions accept an optional `db` session so tests can
inject the test session directly; production creates its own session.

Schedule (configured in celery_app.py beat_schedule):
  mark_overdue_tasks           — daily at 00:05 UTC
  auto_proceed_speaker_mapping — every 6 hours
  auto_complete_meetings       — daily at 00:15 UTC
  send_reminder_emails_3d      — daily at 08:00 UTC (3-day window)
  send_reminder_emails_1d      — daily at 08:00 UTC (1-day window)
  cleanup_expired_tokens       — weekly on Monday 03:00 UTC
"""

from __future__ import annotations

import contextlib
from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

from app.core.celery_app import celery_app
from app.core.logging import get_logger
from app.jobs._loop import run_async
import app.jobs._model_registry  # noqa: F401 — ensures all FK-referenced tables are in metadata

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

log = get_logger(__name__)


# ── Session factory helper ─────────────────────────────────────────────────────

@contextlib.asynccontextmanager
async def _get_db(db: "AsyncSession | None" = None):
    """Yield db — either the injected test session or a fresh real session."""
    if db is not None:
        yield db
        return
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    async with AsyncSessionLocal() as session:
        yield session


def _run(coro):
    return run_async(coro)


# ── 1. Mark overdue tasks ──────────────────────────────────────────────────────

async def _do_mark_overdue(db: "AsyncSession | None" = None) -> dict:
    from sqlalchemy import func, select, update  # noqa: PLC0415

    from app.common.enums import TaskStatus  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415

    today = date.today()
    async with _get_db(db) as session:
        count_result = await session.execute(
            select(func.count()).select_from(Task).where(
                Task.due_date < today,
                Task.is_overdue.is_(False),
                Task.status.in_([TaskStatus.ACTIVE.value, TaskStatus.APPROVED.value]),
            )
        )
        count = count_result.scalar_one()

        await session.execute(
            update(Task)
            .where(
                Task.due_date < today,
                Task.is_overdue.is_(False),
                Task.status.in_([TaskStatus.ACTIVE.value, TaskStatus.APPROVED.value]),
            )
            .values(is_overdue=True)
        )
        if db is None:
            await session.commit()

    log.info("scheduled.overdue_marked", count=count, date=str(today))
    return {"marked_overdue": count}


@celery_app.task(
    name="app.jobs.scheduled_tasks.mark_overdue_tasks",
    queue="celery",
)
def mark_overdue_tasks() -> dict:
    """Set is_overdue=True on ACTIVE/APPROVED tasks whose due_date has passed."""
    try:
        return _run(_do_mark_overdue())
    except Exception as exc:
        log.error("scheduled.overdue_failed", error=str(exc))
        raise


# ── 2. Auto-proceed speaker mapping (72h timeout) ─────────────────────────────

async def _do_auto_proceed(db: "AsyncSession | None" = None) -> dict:
    from sqlalchemy import select  # noqa: PLC0415

    from app.common.enums import MeetingStatus  # noqa: PLC0415
    from app.config.constants import AUTO_PROCEED_HOURS  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.speakers.service import auto_proceed_with_generic_labels  # noqa: PLC0415

    cutoff = datetime.now(timezone.utc) - timedelta(hours=AUTO_PROCEED_HOURS)
    proceeded = 0

    async with _get_db(db) as session:
        result = await session.execute(
            select(Meeting).where(
                Meeting.status == MeetingStatus.NEEDS_SPEAKER_MAPPING.value,
                Meeting.updated_at < cutoff,
            )
        )
        stalled = result.scalars().all()

        for meeting in stalled:
            try:
                await auto_proceed_with_generic_labels(session, meeting.meeting_id)
                proceeded += 1
                log.info(
                    "scheduled.auto_proceed",
                    meeting_id=str(meeting.meeting_id),
                    stalled_hours=AUTO_PROCEED_HOURS,
                )
            except Exception as exc:
                log.error(
                    "scheduled.auto_proceed_failed",
                    meeting_id=str(meeting.meeting_id),
                    error=str(exc),
                )

        if db is None:
            await session.commit()

    return {"auto_proceeded": proceeded}


@celery_app.task(
    name="app.jobs.scheduled_tasks.auto_proceed_speaker_mapping",
    queue="celery",
)
def auto_proceed_speaker_mapping() -> dict:
    """Auto-proceed meetings stuck in NEEDS_SPEAKER_MAPPING for > AUTO_PROCEED_HOURS."""
    try:
        return _run(_do_auto_proceed())
    except Exception as exc:
        log.error("scheduled.auto_proceed_job_failed", error=str(exc))
        raise


# ── 3. Auto-complete meetings ──────────────────────────────────────────────────

async def _do_auto_complete(db: "AsyncSession | None" = None) -> dict:
    from sqlalchemy import func, select  # noqa: PLC0415

    from app.common.enums import MeetingStatus, TaskStatus  # noqa: PLC0415
    from app.modules.auth.models import User  # noqa: PLC0415 — registers users table before Task FK resolves
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415

    terminal_statuses = {TaskStatus.DONE.value, TaskStatus.CANCELLED.value}
    completed_count = 0

    async with _get_db(db) as session:
        result = await session.execute(
            select(Meeting).where(Meeting.status == MeetingStatus.ACTIVE.value)
        )
        active_meetings = result.scalars().all()

        for meeting in active_meetings:
            open_result = await session.execute(
                select(func.count()).select_from(Task).where(
                    Task.meeting_id == meeting.meeting_id,
                    Task.status.notin_(terminal_statuses),
                )
            )
            open_count = open_result.scalar_one()

            total_result = await session.execute(
                select(func.count()).select_from(Task).where(
                    Task.meeting_id == meeting.meeting_id
                )
            )
            total = total_result.scalar_one()

            if total > 0 and open_count == 0:
                meeting.status = MeetingStatus.COMPLETED.value
                completed_count += 1
                log.info(
                    "scheduled.meeting_completed",
                    meeting_id=str(meeting.meeting_id),
                    total_tasks=total,
                )

        if db is None:
            await session.commit()

    return {"auto_completed": completed_count}


@celery_app.task(
    name="app.jobs.scheduled_tasks.auto_complete_meetings",
    queue="celery",
)
def auto_complete_meetings() -> dict:
    """Mark meetings as COMPLETED when all tasks are DONE or CANCELLED."""
    try:
        return _run(_do_auto_complete())
    except Exception as exc:
        log.error("scheduled.auto_complete_failed", error=str(exc))
        raise


# ── 4. Token cleanup ───────────────────────────────────────────────────────────

async def _do_cleanup_tokens(db: "AsyncSession | None" = None) -> dict:
    from sqlalchemy import delete, func, select  # noqa: PLC0415

    from app.modules.tasks.models import SecureTaskToken  # noqa: PLC0415

    # expires_at is TIMESTAMP WITHOUT TIME ZONE — compare with naive UTC
    now = datetime.utcnow()
    async with _get_db(db) as session:
        count_result = await session.execute(
            select(func.count()).select_from(SecureTaskToken).where(
                (SecureTaskToken.expires_at < now) | SecureTaskToken.is_revoked.is_(True)
            )
        )
        count = count_result.scalar_one()

        await session.execute(
            delete(SecureTaskToken).where(
                (SecureTaskToken.expires_at < now) | SecureTaskToken.is_revoked.is_(True)
            )
        )
        if db is None:
            await session.commit()

    log.info("scheduled.tokens_cleaned", deleted=count)
    return {"tokens_deleted": count}


@celery_app.task(
    name="app.jobs.scheduled_tasks.cleanup_expired_tokens",
    queue="celery",
)
def cleanup_expired_tokens() -> dict:
    """Purge expired and revoked SecureTaskTokens from the database."""
    try:
        return _run(_do_cleanup_tokens())
    except Exception as exc:
        log.error("scheduled.token_cleanup_failed", error=str(exc))
        raise
