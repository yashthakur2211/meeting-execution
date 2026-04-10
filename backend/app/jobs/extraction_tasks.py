"""Celery tasks for GPT-4o task extraction and pipeline finalization.

Pipeline position: Steps 2 and 4 of 4
    transcribe_audio → extract_tasks → generate_summary → finalize_processing

extract_tasks:
1. Loads the formatted transcript (with speaker names resolved via SpeakerMapping).
2. Loads attendee list (name → email) for the model to resolve identities.
3. Calls AzureOpenAIClient.extract_from_transcript().
4. Persists extracted tasks via tasks.service.create_tasks_from_extraction().
5. Stores meeting_confidence_score (mean confidence of all extracted tasks).
6. Passes meeting_id forward in the chain.

finalize_processing:
- Sets meeting.status = NEEDS_REVIEW so the organizer sees the review UI.
"""

from __future__ import annotations

import uuid

from celery import Task
from sqlalchemy import select

from app.common.enums import MeetingStatus
from app.core.celery_app import celery_app
from app.core.logging import get_logger
from app.jobs._loop import run_async
import app.jobs._model_registry  # noqa: F401 — ensures all FK-referenced tables are in metadata

log = get_logger(__name__)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _run_async(coro):
    return run_async(coro)


async def _do_extract(meeting_id: str) -> str:
    """Core async extraction logic."""
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.azure_openai.client import azure_openai_client  # noqa: PLC0415
    from app.modules.attendance.models import Attendance  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.service import (  # noqa: PLC0415
            create_tasks_from_extraction,
            create_follow_up_tasks_from_extraction,
        )
    from app.modules.transcripts.service import get_formatted_transcript  # noqa: PLC0415

    mid = uuid.UUID(meeting_id)

    async with AsyncSessionLocal() as db:
        # ── Load meeting ───────────────────────────────────────────────────
        meeting_result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == mid)
        )
        meeting = meeting_result.scalar_one()

        if meeting.status == MeetingStatus.CANCELLED.value:
            log.info("pipeline.extract_skipped", meeting_id=meeting_id, reason="cancelled")
            return meeting_id

        # ── Load attendees for email resolution ────────────────────────────
        att_result = await db.execute(
            select(Attendance).where(Attendance.meeting_id == mid)
        )
        attendees = att_result.scalars().all()
        attendee_list = [
            {"name": a.name or "", "email": a.email}
            for a in attendees
            if a.email
        ]

        # ── Get formatted transcript (uses resolved speaker names if available)
        from app.modules.speakers.models import SpeakerMapping  # noqa: PLC0415
        mapping_result = await db.execute(
            select(SpeakerMapping).where(SpeakerMapping.meeting_id == mid)
        )
        speaker_name_map = {
            m.speaker_label: m.mapped_email
            for m in mapping_result.scalars().all()
            if m.mapped_email
        } or None

        transcript = await get_formatted_transcript(db, mid, speaker_name_map=speaker_name_map)
        if not transcript.strip():
            raise ValueError(f"Empty transcript for meeting {meeting_id}")

        log.info(
            "extraction.start",
            meeting_id=meeting_id,
            transcript_len=len(transcript),
            attendees=len(attendee_list),
        )

        # ── Call GPT-4o ────────────────────────────────────────────────────
        result = await azure_openai_client.extract_from_transcript(
            transcript, attendees=attendee_list if attendee_list else None
        )

        log.info(
            "extraction.llm_complete",
            meeting_id=meeting_id,
            tasks=len(result.tasks),
            decisions=len(result.decisions),
        )

        # ── Persist regular tasks ──────────────────────────────────────────
        tasks = await create_tasks_from_extraction(
            db, mid, result, created_by=meeting.organizer_id
        )

        # ── Persist follow-up tasks (tracked as real tasks now) ────────────
        follow_up_tasks = await create_follow_up_tasks_from_extraction(
            db, mid, result, created_by=meeting.organizer_id
        )
        all_tasks = tasks + follow_up_tasks

        # ── Persist insights (decisions + risks; follow-ups are tasks now) ──
        await _persist_insights(db, mid, result)

        # ── Update meeting confidence score ────────────────────────────────
        if all_tasks:
            avg_confidence = sum(
                float(t.confidence or 0) for t in all_tasks
            ) / len(all_tasks)
            meeting.meeting_confidence_score = round(avg_confidence, 3)

        await db.commit()

        # ── Pass summary to next pipeline step via Redis ────────────────────
        # Transient ORM attributes don't survive across Celery task boundaries
        # (each step opens a fresh DB session).  Store in Redis instead so
        # generate_summary can read it without a second LLM call.
        if result.summary:
            import json as _json  # noqa: PLC0415
            import redis as _redis  # noqa: PLC0415
            from app.config.settings import settings as _s  # noqa: PLC0415
            r = _redis.from_url(_s.REDIS_URL, decode_responses=True)
            r.setex(
                f"pipeline_summary:{meeting_id}",
                3600,  # 1-hour TTL; deleted by generate_summary after use
                _json.dumps({"summary": result.summary}),
            )

    log.info("extraction.complete", meeting_id=meeting_id, tasks_count=len(all_tasks))
    return meeting_id


async def _persist_insights(db, meeting_id: uuid.UUID, result) -> None:
    """Persist extracted decisions and risks to the DB.

    Follow-ups are now created as real Task records (task_type='follow_up')
    by create_follow_up_tasks_from_extraction — they are NOT stored here.
    """
    from app.modules.insights.models import MeetingDecision, MeetingRisk  # noqa: PLC0415

    for dec in result.decisions:
        if dec.decision.strip():
            db.add(MeetingDecision(
                meeting_id=meeting_id,
                decision=dec.decision,
                context=dec.context or None,
            ))

    for risk in result.risks_or_gaps:
        if risk.issue.strip():
            db.add(MeetingRisk(
                meeting_id=meeting_id,
                issue=risk.issue,
                impact=risk.impact or None,
            ))

    log.info(
        "insights.persisted",
        meeting_id=str(meeting_id),
        decisions=len(result.decisions),
        risks=len(result.risks_or_gaps),
    )


async def _do_finalize(meeting_id: str) -> str:
    """Set meeting status to NEEDS_REVIEW after pipeline completes."""
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415

    mid = uuid.UUID(meeting_id)

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == mid)
        )
        meeting = result.scalar_one()

        if meeting.status == MeetingStatus.CANCELLED.value:
            log.info("pipeline.finalize_skipped", meeting_id=meeting_id, reason="cancelled")
            return meeting_id

        meeting.status = MeetingStatus.NEEDS_REVIEW.value
        await db.commit()

    log.info("pipeline.finalized", meeting_id=meeting_id)
    return meeting_id


# ── Celery tasks ───────────────────────────────────────────────────────────────

@celery_app.task(
    bind=True,
    name="app.jobs.extraction_tasks.extract_tasks",
    max_retries=3,
    default_retry_delay=30,
    queue="pipeline",
)
def extract_tasks(self: Task, meeting_id: str) -> str:
    """Celery entry point for GPT-4o extraction.

    Retries up to 3 times on transient errors (rate limits, network).
    """
    try:
        return _run_async(_do_extract(meeting_id))
    except Exception as exc:
        log.error(
            "extraction.failed",
            meeting_id=meeting_id,
            error=str(exc),
            attempt=self.request.retries,
        )
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.jobs.extraction_tasks.finalize_processing",
    queue="pipeline",
)
def finalize_processing(meeting_id: str) -> str:
    """Final pipeline step — sets meeting to NEEDS_REVIEW."""
    try:
        return _run_async(_do_finalize(meeting_id))
    except Exception as exc:
        log.error("finalize.failed", meeting_id=meeting_id, error=str(exc))
        raise
