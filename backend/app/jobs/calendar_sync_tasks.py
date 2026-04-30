"""Celery tasks for periodic calendar synchronisation.

Beat schedule (added to celery_app.py):
  sync-all-calendars  — every 10 minutes, fan out per-user sync tasks
"""

from __future__ import annotations

import uuid

import structlog

from app.core.celery_app import celery_app
from app.jobs._loop import run_async

log = structlog.get_logger(__name__)


@celery_app.task(
    name="app.jobs.calendar_sync_tasks.sync_user_calendars",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def sync_user_calendars(self, user_id_str: str) -> dict:  # type: ignore[override]
    """Sync all connected calendars for a single user.

    Called directly after OAuth connection, and fanned out by
    ``sync_all_calendars_beat`` every 10 minutes.
    """
    user_id = uuid.UUID(user_id_str)

    async def _run() -> dict:
        from sqlalchemy.ext.asyncio import AsyncSession  # noqa: PLC0415

        from app.core.database import engine  # noqa: PLC0415
        from app.modules.calendar.service import \
            sync_all_for_user  # noqa: PLC0415

        async with AsyncSession(engine, expire_on_commit=False) as db:
            async with db.begin():
                return await sync_all_for_user(db, user_id)

    try:
        result = run_async(_run())
        log.info("calendar_sync_tasks.user_done", user_id=user_id_str, **result)
        return result
    except Exception as exc:  # noqa: BLE001
        log.error(
            "calendar_sync_tasks.user_failed", user_id=user_id_str, error=str(exc)
        )
        raise self.retry(exc=exc)


@celery_app.task(name="app.jobs.calendar_sync_tasks.sync_all_calendars_beat")
def sync_all_calendars_beat() -> dict:
    """Fan out per-user sync tasks for every user with active connected accounts.

    Runs every 10 minutes via Celery Beat.
    """

    async def _get_user_ids() -> list[str]:
        from sqlalchemy import select  # noqa: PLC0415
        from sqlalchemy.ext.asyncio import AsyncSession  # noqa: PLC0415

        from app.core.database import engine  # noqa: PLC0415
        from app.modules.calendar.models import \
            ConnectedAccount  # noqa: PLC0415

        async with AsyncSession(engine, expire_on_commit=False) as db:
            result = await db.execute(
                select(ConnectedAccount.user_id)
                .where(ConnectedAccount.is_active.is_(True))
                .distinct()
            )
            return [str(row[0]) for row in result.all()]

    user_ids = run_async(_get_user_ids())
    dispatched = 0
    for uid in user_ids:
        sync_user_calendars.delay(uid)
        dispatched += 1

    log.info("calendar_sync_tasks.beat_dispatched", dispatched=dispatched)
    return {"dispatched": dispatched}
