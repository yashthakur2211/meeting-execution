"""Speaker mapping service.

Responsibilities:
- get_unmapped_speakers: finds speaker labels with no mapping, returns sample quotes.
- submit_mappings: upserts SpeakerMapping rows, triggers re-extraction if all resolved.
- get_all_mappings: returns current mapping state for a meeting.
- auto_proceed_fallback: used by the 72h timeout job to continue with generic labels.
"""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import MeetingStatus
from app.core.logging import get_logger
from app.modules.speakers.models import SpeakerMapping
from app.modules.speakers.schemas import (MappingResult, SpeakerSample,
                                          UnmappedSpeaker)
from app.modules.transcripts.models import TranscriptSegment

log = get_logger(__name__)

# Max samples shown per speaker in the mapping modal
_SAMPLES_PER_SPEAKER = 3
# Min chars for a sample to be meaningful
_MIN_SAMPLE_LEN = 20


# ── Read ───────────────────────────────────────────────────────────────────────


async def get_all_speaker_labels(db: AsyncSession, meeting_id: uuid.UUID) -> list[str]:
    """Return distinct speaker labels from transcript_segments."""
    result = await db.execute(
        select(TranscriptSegment.speaker_label)
        .where(TranscriptSegment.meeting_id == meeting_id)
        .distinct()
    )
    return [row[0] for row in result.all()]


async def get_existing_mappings(
    db: AsyncSession, meeting_id: uuid.UUID
) -> dict[str, str]:
    """Return {speaker_label: mapped_email} for all mapped speakers."""
    result = await db.execute(
        select(SpeakerMapping).where(SpeakerMapping.meeting_id == meeting_id)
    )
    return {
        m.speaker_label: m.mapped_email
        for m in result.scalars().all()
        if m.mapped_email
    }


async def get_unmapped_speakers(
    db: AsyncSession, meeting_id: uuid.UUID
) -> tuple[list[UnmappedSpeaker], int]:
    """Return unmapped speaker labels with sample quotes.

    Returns (unmapped_list, total_speaker_count).
    """
    all_labels = await get_all_speaker_labels(db, meeting_id)
    existing = await get_existing_mappings(db, meeting_id)

    unmapped_labels = [lbl for lbl in all_labels if lbl not in existing]

    unmapped: list[UnmappedSpeaker] = []
    for label in sorted(unmapped_labels):
        samples = await _get_samples_for_speaker(db, meeting_id, label)
        unmapped.append(UnmappedSpeaker(speaker_label=label, samples=samples))

    return unmapped, len(all_labels)


async def _get_samples_for_speaker(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    speaker_label: str,
) -> list[SpeakerSample]:
    """Fetch up to _SAMPLES_PER_SPEAKER representative snippets for a speaker."""
    result = await db.execute(
        select(TranscriptSegment)
        .where(
            TranscriptSegment.meeting_id == meeting_id,
            TranscriptSegment.speaker_label == speaker_label,
        )
        .order_by(TranscriptSegment.start_time.asc().nullsfirst())
        .limit(20)  # fetch more, then filter for quality
    )
    segments = result.scalars().all()

    samples: list[SpeakerSample] = []
    for seg in segments:
        text = seg.text.strip()
        if len(text) >= _MIN_SAMPLE_LEN:
            samples.append(
                SpeakerSample(
                    text=text[:150],
                    start_time=float(seg.start_time) if seg.start_time else None,
                )
            )
        if len(samples) >= _SAMPLES_PER_SPEAKER:
            break

    return samples


async def get_all_mappings(
    db: AsyncSession, meeting_id: uuid.UUID
) -> list[SpeakerMapping]:
    result = await db.execute(
        select(SpeakerMapping)
        .where(SpeakerMapping.meeting_id == meeting_id)
        .order_by(SpeakerMapping.speaker_label.asc())
    )
    return list(result.scalars().all())


# ── Write ──────────────────────────────────────────────────────────────────────


async def submit_mappings(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    mappings: list[tuple[str, str]],  # (speaker_label, email)
    mapped_by: str = "manual",
) -> tuple[list[MappingResult], int, bool]:
    """Upsert speaker → email mappings and trigger re-extraction if complete.

    Returns (saved_results, remaining_unmapped_count, re_extraction_triggered).
    """
    from app.modules.meetings.models import Meeting  # noqa: PLC0415

    # Upsert: delete existing rows for the submitted labels, then insert fresh
    labels_submitted = [lbl for lbl, _ in mappings]
    await db.execute(
        delete(SpeakerMapping).where(
            SpeakerMapping.meeting_id == meeting_id,
            SpeakerMapping.speaker_label.in_(labels_submitted),
        )
    )

    saved: list[MappingResult] = []
    for speaker_label, email in mappings:
        mapping = SpeakerMapping(
            meeting_id=meeting_id,
            speaker_label=speaker_label,
            mapped_email=email,
            mapped_by=mapped_by,
        )
        db.add(mapping)
        saved.append(
            MappingResult(
                speaker_label=speaker_label,
                mapped_email=email,
                mapped_by=mapped_by,
            )
        )

    await db.flush()

    # Check how many speakers are still unmapped
    all_labels = await get_all_speaker_labels(db, meeting_id)
    current_mappings = await get_existing_mappings(db, meeting_id)
    remaining = [lbl for lbl in all_labels if lbl not in current_mappings]

    re_triggered = False
    if not remaining:
        # All speakers resolved — update status and kick off re-extraction
        meeting_result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == meeting_id)
        )
        meeting = meeting_result.scalar_one()
        meeting.status = MeetingStatus.PROCESSING.value
        await db.flush()

        _trigger_re_extraction(str(meeting_id))
        re_triggered = True
        log.info(
            "speakers.all_mapped_re_extract",
            meeting_id=str(meeting_id),
            mapped=len(all_labels),
        )
    else:
        log.info(
            "speakers.partial_mapping",
            meeting_id=str(meeting_id),
            remaining=len(remaining),
        )

    return saved, len(remaining), re_triggered


def _trigger_re_extraction(meeting_id: str) -> None:
    """Trigger extraction pipeline via Azure Durable Functions HTTP starter."""
    import asyncio  # noqa: PLC0415

    import httpx  # noqa: PLC0415

    from app.config.settings import settings  # noqa: PLC0415
    from app.core.logging import get_logger  # noqa: PLC0415

    log = get_logger(__name__)
    url = f"{settings.AZURE_FUNCTIONS_BASE_URL}/api/start/extraction/{meeting_id}"
    headers = (
        {"x-functions-key": settings.AZURE_FUNCTIONS_KEY}
        if settings.AZURE_FUNCTIONS_KEY
        else {}
    )

    async def _post() -> None:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(url, headers=headers)
            resp.raise_for_status()

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(_post())
        else:
            loop.run_until_complete(_post())
    except Exception as exc:
        log.error(
            "pipeline.re_extract_trigger_failed", meeting_id=meeting_id, error=str(exc)
        )


# ── Auto-proceed fallback ──────────────────────────────────────────────────────


async def auto_proceed_with_generic_labels(
    db: AsyncSession, meeting_id: uuid.UUID
) -> None:
    """72h timeout fallback: proceed with Speaker_N labels without real names.

    Creates placeholder mappings so the extraction step can continue.
    Sets meeting status to PROCESSING and fires re-extraction.
    """
    from app.modules.meetings.models import Meeting  # noqa: PLC0415

    unmapped, _ = await get_unmapped_speakers(db, meeting_id)

    for speaker in unmapped:
        mapping = SpeakerMapping(
            meeting_id=meeting_id,
            speaker_label=speaker.speaker_label,
            mapped_email=None,  # no real email — extraction will use label as name
            mapped_by="auto_timeout",
        )
        db.add(mapping)

    meeting_result = await db.execute(
        select(Meeting).where(Meeting.meeting_id == meeting_id)
    )
    meeting = meeting_result.scalar_one_or_none()
    if meeting:
        meeting.status = MeetingStatus.PROCESSING.value

    await db.flush()
    _trigger_re_extraction(str(meeting_id))
    log.info("speakers.auto_proceed", meeting_id=str(meeting_id))
