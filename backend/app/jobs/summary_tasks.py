"""Celery task for persisting meeting summaries.

Pipeline position: Step 3 of 4
    transcribe_audio → extract_tasks → generate_summary → finalize_processing

generate_summary:
1. Loads extraction result data from the meeting record.
2. If no summary text was produced by the LLM, generates a fallback placeholder.
3. Persists to meeting_summaries table.
4. Passes meeting_id forward to finalize_processing.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select

from app.common.enums import MeetingStatus
from app.core.celery_app import celery_app
from app.core.logging import get_logger
from app.jobs._loop import run_async
import app.jobs._model_registry  # noqa: F401 — ensures all FK-referenced tables are in metadata

log = get_logger(__name__)


# ── Helper ─────────────────────────────────────────────────────────────────────

def _run_async(coro):
    return run_async(coro)


async def _do_generate_summary(meeting_id: str) -> str:
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415

    mid = uuid.UUID(meeting_id)

    async with AsyncSessionLocal() as db:
        # Load meeting
        meeting_result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == mid)
        )
        meeting = meeting_result.scalar_one()

        if meeting.status == MeetingStatus.CANCELLED.value:
            log.info("pipeline.summary_skipped", meeting_id=meeting_id, reason="cancelled")
            return meeting_id

        # Check if a summary row already exists (avoid duplicates on retry)
        from app.modules.summaries.models import MeetingSummary  # noqa: PLC0415
        existing = await db.execute(
            select(MeetingSummary).where(MeetingSummary.meeting_id == mid)
        )
        if existing.scalar_one_or_none():
            log.info("summary.already_exists", meeting_id=meeting_id)
            return meeting_id

        # Build summary content — read from Redis (set by extraction_tasks)
        summary_text: str = ""
        try:
            import json as _json  # noqa: PLC0415
            import redis as _redis  # noqa: PLC0415
            from app.config.settings import settings as _s  # noqa: PLC0415
            r = _redis.from_url(_s.REDIS_URL, decode_responses=True)
            key = f"pipeline_summary:{meeting_id}"
            raw = r.get(key)
            if raw:
                r.delete(key)
                summary_text = _json.loads(raw).get("summary", "")
        except Exception as _e:
            log.warning("summary.redis_read_failed", meeting_id=meeting_id, error=str(_e))

        if not summary_text:
            # Fallback: task count summary when Redis value is unavailable
            tasks_result = await db.execute(
                select(Task).where(Task.meeting_id == mid)
            )
            tasks = tasks_result.scalars().all()
            summary_text = (
                f"Meeting processed. {len(tasks)} action item(s) extracted."
            )

        summary = MeetingSummary(
            meeting_id=mid,
            content=summary_text,
            generated_by="ai",
        )
        db.add(summary)
        await db.commit()

    log.info("summary.saved", meeting_id=meeting_id)
    return meeting_id


# ── Celery task ────────────────────────────────────────────────────────────────

@celery_app.task(
    bind=True,
    name="app.jobs.summary_tasks.generate_summary",
    max_retries=2,
    default_retry_delay=15,
    queue="pipeline",
)
def generate_summary(self, meeting_id: str) -> str:  # type: ignore[no-untyped-def]
    """Persist the meeting summary to the meeting_summaries table."""
    try:
        return _run_async(_do_generate_summary(meeting_id))
    except Exception as exc:
        log.error(
            "summary.failed",
            meeting_id=meeting_id,
            error=str(exc),
            attempt=self.request.retries,
        )
        raise self.retry(exc=exc)
