"""Activity functions for GPT-4o task extraction and pipeline finalization.

Pipeline position: Steps 2 and 4 of 4
    transcribe_audio → extract_tasks → generate_summary → finalize_processing

Called by Azure Durable Functions activities in function_app.py.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select

import app.jobs._model_registry  # noqa: F401 — ensures all FK-referenced tables are in metadata
from app.common.enums import MeetingStatus
from app.core.logging import get_logger

log = get_logger(__name__)


async def _do_extract(meeting_id: str) -> str:
    """Core async extraction logic."""
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.azure_openai.client import (  # noqa: PLC0415
        azure_openai_client,
    )
    from app.modules.attendance.models import Attendance  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.service import (  # noqa: PLC0415
        create_follow_up_tasks_from_extraction,
        create_tasks_from_extraction,
    )
    from app.modules.transcripts.service import (  # noqa: PLC0415
        get_formatted_transcript,
    )

    mid = uuid.UUID(meeting_id)

    async with AsyncSessionLocal() as db:
        # ── Load meeting ───────────────────────────────────────────────────
        meeting_result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == mid)
        )
        meeting = meeting_result.scalar_one()

        if meeting.status == MeetingStatus.CANCELLED.value:
            log.info(
                "pipeline.extract_skipped", meeting_id=meeting_id, reason="cancelled"
            )
            return meeting_id

        # ── Load attendees for email resolution ────────────────────────────
        att_result = await db.execute(
            select(Attendance).where(Attendance.meeting_id == mid)
        )
        attendees = att_result.scalars().all()
        attendee_list = [
            {"name": a.name or "", "email": a.email} for a in attendees if a.email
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

        transcript = await get_formatted_transcript(
            db, mid, speaker_name_map=speaker_name_map
        )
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

        # ── Enforce task quota before creation ────────────────────────────
        if meeting.organizer_id:
            from app.modules.subscription.service import get_task_slots_remaining  # noqa: PLC0415
            slots = await get_task_slots_remaining(db, meeting.organizer_id)
            if slots == 0:
                log.warning("extraction.task_quota_full", meeting_id=meeting_id)
                result.tasks = []
                result.follow_ups = []
            elif slots != -1:
                total_wanted = len(result.tasks) + len(result.follow_ups)
                if total_wanted > slots:
                    # Fill regular tasks first, then follow-ups with remaining slots
                    task_cap = min(len(result.tasks), slots)
                    followup_cap = max(0, slots - task_cap)
                    result.tasks = result.tasks[:task_cap]
                    result.follow_ups = result.follow_ups[:followup_cap]
                    log.info(
                        "extraction.task_quota_truncated",
                        meeting_id=meeting_id,
                        wanted=total_wanted,
                        allowed=slots,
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

        # ── Track tasks against monthly quota ──────────────────────────────
        if all_tasks and meeting.organizer_id:
            from app.modules.subscription.service import increment_tasks  # noqa: PLC0415
            await increment_tasks(db, meeting.organizer_id, len(all_tasks))

        # ── Persist insights (decisions + risks; follow-ups are tasks now) ──
        await _persist_insights(db, mid, result)

        # ── Update meeting confidence score ────────────────────────────────
        if all_tasks:
            avg_confidence = sum(float(t.confidence or 0) for t in all_tasks) / len(
                all_tasks
            )
            meeting.meeting_confidence_score = round(avg_confidence, 3)

        await db.commit()

    log.info("extraction.complete", meeting_id=meeting_id, tasks_count=len(all_tasks))
    # Return summary text alongside meeting_id — the orchestrator passes it
    # directly to generate_summary so no Redis inter-step storage is needed.
    return {"meeting_id": meeting_id, "summary": result.summary or ""}


async def _persist_insights(db, meeting_id: uuid.UUID, result) -> None:
    """Persist extracted decisions and risks to the DB.

    Follow-ups are now created as real Task records (task_type='follow_up')
    by create_follow_up_tasks_from_extraction — they are NOT stored here.
    """
    from app.modules.insights.models import MeetingDecision  # noqa: PLC0415
    from app.modules.insights.models import MeetingRisk

    for dec in result.decisions:
        if dec.decision.strip():
            db.add(
                MeetingDecision(
                    meeting_id=meeting_id,
                    decision=dec.decision,
                    context=dec.context or None,
                )
            )

    for risk in result.risks_or_gaps:
        if risk.issue.strip():
            db.add(
                MeetingRisk(
                    meeting_id=meeting_id,
                    issue=risk.issue,
                    impact=risk.impact or None,
                )
            )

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
        result = await db.execute(select(Meeting).where(Meeting.meeting_id == mid))
        meeting = result.scalar_one()

        if meeting.status == MeetingStatus.CANCELLED.value:
            log.info(
                "pipeline.finalize_skipped", meeting_id=meeting_id, reason="cancelled"
            )
            return meeting_id

        meeting.status = MeetingStatus.NEEDS_REVIEW.value
        await db.commit()

    log.info("pipeline.finalized", meeting_id=meeting_id)
    return meeting_id
