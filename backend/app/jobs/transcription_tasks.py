"""Celery tasks for meeting transcription and speaker auto-mapping.

Pipeline position: Step 1 of 4
    transcribe_audio → extract_tasks → generate_summary → finalize_processing

This task:
1. Loads the recording blob URL from the DB.
2. Calls Azure Speech Batch Transcription API.
3. Saves diarized segments to transcript_segments.
4. Attempts automatic speaker → attendee name matching.
5. If any speakers remain unidentified, sets status = NEEDS_SPEAKER_MAPPING.
6. Otherwise returns meeting_id for the next chain step (extract_tasks).
"""

import re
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


async def _do_transcribe(meeting_id: str) -> str:
    """Core async transcription logic — called by the Celery task."""
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.azure_speech.client import azure_speech_client  # noqa: PLC0415
    from app.integrations.storage.azure_blob import blob_storage  # noqa: PLC0415
    from app.modules.attendance.models import Attendance  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.recordings.models import Recording  # noqa: PLC0415
    from app.modules.speakers.models import SpeakerMapping  # noqa: PLC0415
    from app.modules.transcripts.service import save_segments  # noqa: PLC0415

    mid = uuid.UUID(meeting_id)

    async with AsyncSessionLocal() as db:
        # ── Load recording ─────────────────────────────────────────────────
        rec_result = await db.execute(
            select(Recording).where(Recording.meeting_id == mid)
        )
        recording = rec_result.scalar_one_or_none()
        if not recording:
            raise ValueError(f"No recording found for meeting {meeting_id}")

        # Generate a short-lived SAS URL so Azure Speech can access the blob
        sas_url = await blob_storage.generate_sas_url(recording.blob_url, expiry_hours=2)
        log.info("transcription.start", meeting_id=meeting_id)

        # ── Transcribe ─────────────────────────────────────────────────────
        result = await azure_speech_client.transcribe_with_diarization(sas_url)

        # ── Save segments ──────────────────────────────────────────────────
        await save_segments(db, mid, result.segments)

        # ── Auto speaker mapping ───────────────────────────────────────────
        attendees_result = await db.execute(
            select(Attendance).where(Attendance.meeting_id == mid)
        )
        attendees = attendees_result.scalars().all()
        attendee_names = {
            a.name.lower().strip(): a.email
            for a in attendees
            if a.name
        }

        auto_mapped: set[str] = set()
        for speaker_label in result.speaker_labels:
            email = _match_speaker_to_attendee(
                speaker_label, result.segments, attendee_names
            )
            if email:
                mapping = SpeakerMapping(
                    meeting_id=mid,
                    speaker_label=speaker_label,
                    mapped_email=email,
                    mapped_by="auto",
                )
                db.add(mapping)
                auto_mapped.add(speaker_label)

        await db.flush()

        # ── Set meeting status ─────────────────────────────────────────────
        unresolved = set(result.speaker_labels) - auto_mapped
        meeting_result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == mid)
        )
        meeting = meeting_result.scalar_one()

        if meeting.status == MeetingStatus.CANCELLED.value:
            log.info("pipeline.transcribe_skipped", meeting_id=meeting_id, reason="cancelled")
            return meeting_id

        if unresolved and attendees:
            # Attendees exist but some speakers couldn't be matched
            meeting.status = MeetingStatus.NEEDS_SPEAKER_MAPPING.value
            log.info(
                "transcription.needs_mapping",
                meeting_id=meeting_id,
                unresolved=list(unresolved),
            )
        else:
            # No attendee list OR all speakers matched — proceed to extraction
            meeting.status = MeetingStatus.PROCESSING.value

        await db.commit()

    log.info("transcription.complete", meeting_id=meeting_id)
    return meeting_id


def _match_speaker_to_attendee(
    speaker_label: str,
    segments,
    attendee_names: dict[str, str],
) -> str | None:
    """Heuristic: scan segments from *speaker_label* for name self-introductions.

    Looks for patterns like:
      "Hi I'm John",  "This is Sarah", "My name is Alex"
    and matches them against the attendee name list.

    Returns the matched attendee email or None.
    """
    introduction_patterns = [
        r"(?:i am|i'm|this is|my name is)\s+([a-z]+)",
    ]
    speaker_text = " ".join(
        seg.text.lower()
        for seg in segments
        if seg.speaker_label == speaker_label
    )

    for pattern in introduction_patterns:
        for match in re.finditer(pattern, speaker_text):
            name = match.group(1).strip()
            if name in attendee_names:
                return attendee_names[name]

    return None


# ── Celery tasks ───────────────────────────────────────────────────────────────

@celery_app.task(
    bind=True,
    name="app.jobs.transcription_tasks.transcribe_audio",
    max_retries=3,
    default_retry_delay=60,
    queue="pipeline",
)
def transcribe_audio(self: Task, meeting_id: str) -> str:
    """Celery entry point for transcription.

    Retries up to 3 times on transient errors (network, Azure throttle).
    On permanent failure, raises so the chain's error handler fires.
    """
    try:
        return _run_async(_do_transcribe(meeting_id))
    except Exception as exc:
        log.error(
            "transcription.failed",
            meeting_id=meeting_id,
            error=str(exc),
            attempt=self.request.retries,
        )
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.jobs.transcription_tasks.handle_pipeline_failure",
    queue="pipeline",
)
def handle_pipeline_failure(request, exc, traceback) -> None:  # type: ignore[no-untyped-def]
    """Called by Celery when any step in the processing chain fails permanently.

    Sets meeting.status = PROCESSING_FAILED so the organiser sees an error state.
    """
    # Extract meeting_id from the failed task's args
    meeting_id: str | None = None
    if request.args:
        meeting_id = str(request.args[0])

    log.error(
        "pipeline.failed",
        meeting_id=meeting_id,
        error=str(exc),
    )

    if not meeting_id:
        return

    async def _set_failed(mid: str) -> None:
        from app.core.database import AsyncSessionLocal  # noqa: PLC0415
        from app.modules.meetings.models import Meeting  # noqa: PLC0415

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Meeting).where(Meeting.meeting_id == uuid.UUID(mid))
            )
            meeting = result.scalar_one_or_none()
            if meeting:
                if meeting.status == MeetingStatus.CANCELLED.value:
                    log.info("pipeline.failure_skipped", meeting_id=mid, reason="cancelled")
                    return
                meeting.status = MeetingStatus.PROCESSING_FAILED.value
                await db.commit()

    _run_async(_set_failed(meeting_id))


@celery_app.task(
    name="app.jobs.transcription_tasks.re_extract_with_mappings",
    queue="pipeline",
)
def re_extract_with_mappings(meeting_id: str) -> str:
    """Re-run extraction after speaker mapping is submitted.

    Called by the speakers module once all labels are resolved.
    Rebuilds the formatted transcript with real identities, then
    chains into extract_tasks again.
    """
    log.info("pipeline.re_extract", meeting_id=meeting_id)

    from app.workflows.processing_pipeline import start_processing_pipeline  # noqa: PLC0415
    # Skip transcription (already done) — start from extraction
    from celery import chain, signature  # noqa: PLC0415

    chain(
        signature("app.jobs.extraction_tasks.extract_tasks", args=[meeting_id]),
        signature("app.jobs.summary_tasks.generate_summary"),
        signature("app.jobs.extraction_tasks.finalize_processing"),
    ).on_error(
        signature("app.jobs.transcription_tasks.handle_pipeline_failure")
    ).delay()

    return meeting_id
