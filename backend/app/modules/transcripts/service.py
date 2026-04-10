"""Transcript segment persistence and retrieval."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.integrations.azure_speech.schemas import DiarizedSegment
from app.modules.transcripts.models import TranscriptSegment

log = get_logger(__name__)


async def save_segments(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    segments: list[DiarizedSegment],
) -> list[TranscriptSegment]:
    """Bulk-insert diarized segments for *meeting_id*.

    Existing segments for this meeting are deleted first so that
    reprocessing (e.g. after speaker mapping) produces a clean slate.

    Args:
        db: Active async session.
        meeting_id: Parent meeting.
        segments: Ordered list of diarized speech segments.

    Returns:
        The newly inserted ``TranscriptSegment`` rows.
    """
    from sqlalchemy import delete  # noqa: PLC0415

    # Clear stale segments before inserting fresh ones
    await db.execute(
        delete(TranscriptSegment).where(TranscriptSegment.meeting_id == meeting_id)
    )

    rows: list[TranscriptSegment] = [
        TranscriptSegment(
            meeting_id=meeting_id,
            speaker_label=seg.speaker_label,
            text=seg.text,
            start_time=round(seg.start_seconds, 3),
            end_time=round(seg.end_seconds, 3),
        )
        for seg in segments
    ]

    db.add_all(rows)
    await db.flush()

    log.info("transcripts.saved", meeting_id=str(meeting_id), count=len(rows))
    return rows


async def get_segments(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    page: int = 1,
    page_size: int = 100,
) -> tuple[list[TranscriptSegment], int]:
    """Return paginated segments ordered by start_time."""
    total_result = await db.execute(
        select(func.count()).where(TranscriptSegment.meeting_id == meeting_id)
    )
    total: int = total_result.scalar_one()

    rows = await db.execute(
        select(TranscriptSegment)
        .where(TranscriptSegment.meeting_id == meeting_id)
        .order_by(TranscriptSegment.start_time)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(rows.scalars().all()), total


async def get_formatted_transcript(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    speaker_name_map: dict[str, str] | None = None,
) -> str:
    """Return the full transcript as a ``[Speaker]: text`` string.

    Args:
        db: Active async session.
        meeting_id: Parent meeting.
        speaker_name_map: Optional dict mapping ``Speaker_1`` → ``alice@co.com``
                          (used when speaker mapping is available).

    Returns:
        Multi-line string ready for LLM consumption or display.
    """
    rows = await db.execute(
        select(TranscriptSegment)
        .where(TranscriptSegment.meeting_id == meeting_id)
        .order_by(TranscriptSegment.start_time)
    )
    segments = rows.scalars().all()

    lines: list[str] = []
    for seg in segments:
        label = seg.speaker_label
        if speaker_name_map:
            label = speaker_name_map.get(label, label)
        lines.append(f"[{label}]: {seg.text}")

    return "\n".join(lines)


async def get_unique_speakers(
    db: AsyncSession,
    meeting_id: uuid.UUID,
) -> list[str]:
    """Return distinct speaker labels ordered by first appearance."""
    rows = await db.execute(
        select(TranscriptSegment.speaker_label)
        .where(TranscriptSegment.meeting_id == meeting_id)
        .order_by(TranscriptSegment.start_time)
        .distinct()
    )
    return [r[0] for r in rows.fetchall()]
