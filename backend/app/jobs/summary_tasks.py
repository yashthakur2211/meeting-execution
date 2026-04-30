"""Activity function for persisting meeting summaries.

Pipeline position: Step 3 of 4
    transcribe_audio → extract_tasks → generate_summary → finalize_processing

Called by Azure Durable Functions activity in function_app.py.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select

import app.jobs._model_registry  # noqa: F401 — ensures all FK-referenced tables are in metadata
from app.common.enums import MeetingStatus
from app.core.logging import get_logger

log = get_logger(__name__)


async def _do_generate_summary(meeting_id: str, summary_text: str = "") -> str:
    """Persist the meeting summary.

    Args:
        meeting_id:   UUID string of the meeting.
        summary_text: Summary prose produced by the extraction step.
                      When empty, falls back to a task-count placeholder.
    """
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415

    mid = uuid.UUID(meeting_id)

    async with AsyncSessionLocal() as db:
        meeting_result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == mid)
        )
        meeting = meeting_result.scalar_one()

        if meeting.status == MeetingStatus.CANCELLED.value:
            log.info(
                "pipeline.summary_skipped", meeting_id=meeting_id, reason="cancelled"
            )
            return meeting_id

        # Avoid duplicates on retry
        from app.modules.summaries.models import \
            MeetingSummary  # noqa: PLC0415

        existing = await db.execute(
            select(MeetingSummary).where(MeetingSummary.meeting_id == mid)
        )
        if existing.scalar_one_or_none():
            log.info("summary.already_exists", meeting_id=meeting_id)
            return meeting_id

        if not summary_text:
            tasks_result = await db.execute(select(Task).where(Task.meeting_id == mid))
            tasks = tasks_result.scalars().all()
            summary_text = f"Meeting processed. {len(tasks)} action item(s) extracted."

        db.add(MeetingSummary(meeting_id=mid, content=summary_text, generated_by="ai"))
        await db.commit()

    log.info("summary.saved", meeting_id=meeting_id)
    return meeting_id
