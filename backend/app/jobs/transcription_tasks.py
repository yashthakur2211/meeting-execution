"""Activity function for meeting transcription and speaker auto-mapping.

Pipeline position: Step 1 of 4
    transcribe_audio → extract_tasks → generate_summary → finalize_processing

Called by Azure Durable Functions activity in function_app.py.
"""

import re
import uuid

from sqlalchemy import select

import app.jobs._model_registry  # noqa: F401 — ensures all FK-referenced tables are in metadata
from app.common.enums import MeetingStatus
from app.core.logging import get_logger

log = get_logger(__name__)


async def _do_transcribe(meeting_id: str) -> str:
    """Core async transcription logic."""
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.azure_speech.client import \
        azure_speech_client  # noqa: PLC0415
    from app.integrations.storage.azure_blob import \
        blob_storage  # noqa: PLC0415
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
        sas_url = await blob_storage.generate_sas_url(
            recording.blob_url, expiry_hours=2
        )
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
        attendee_names = {a.name.lower().strip(): a.email for a in attendees if a.name}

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
            log.info(
                "pipeline.transcribe_skipped", meeting_id=meeting_id, reason="cancelled"
            )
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
        seg.text.lower() for seg in segments if seg.speaker_label == speaker_label
    )

    for pattern in introduction_patterns:
        for match in re.finditer(pattern, speaker_text):
            name = match.group(1).strip()
            if name in attendee_names:
                return attendee_names[name]

    return None
