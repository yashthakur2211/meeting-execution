"""Transcript endpoints — paginated segments and formatted full transcript."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.meetings.service import assert_owner, get_meeting_or_404
from app.modules.transcripts.schemas import (FormattedTranscriptResponse,
                                             TranscriptListResponse,
                                             TranscriptSegmentResponse)
from app.modules.transcripts.service import (get_formatted_transcript,
                                             get_segments, get_unique_speakers)

router = APIRouter(prefix="/meetings", tags=["transcripts"])
DbDep = Annotated[AsyncSession, Depends(get_db)]


@router.get(
    "/{meeting_id}/transcript",
    response_model=TranscriptListResponse,
    status_code=status.HTTP_200_OK,
)
async def list_transcript_segments(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
    page: int = 1,
    page_size: int = 100,
) -> TranscriptListResponse:
    """Return paginated transcript segments for a meeting.

    Speaker labels are replaced with mapped emails if speaker mapping has been
    completed, so the UI always shows the resolved identity rather than raw
    diarization labels (e.g. "Guest_0").
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    # Load speaker mappings to resolve labels → emails in the response
    from sqlalchemy import select  # noqa: PLC0415

    from app.modules.speakers.models import SpeakerMapping  # noqa: PLC0415

    mapping_rows = await db.execute(
        select(SpeakerMapping).where(SpeakerMapping.meeting_id == meeting_id)
    )
    speaker_map: dict[str, str] = {
        row.speaker_label: row.mapped_email
        for row in mapping_rows.scalars().all()
        if row.mapped_email
    }

    segments, total = await get_segments(db, meeting_id, page, page_size)

    items: list[TranscriptSegmentResponse] = []
    for seg in segments:
        resp = TranscriptSegmentResponse.model_validate(seg)
        if speaker_map:
            resp.speaker_label = speaker_map.get(seg.speaker_label, seg.speaker_label)
        items.append(resp)

    return TranscriptListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{meeting_id}/transcript/formatted",
    response_model=FormattedTranscriptResponse,
    status_code=status.HTTP_200_OK,
)
async def get_full_transcript(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> FormattedTranscriptResponse:
    """Return the full transcript as a single formatted string.

    Speaker labels are replaced with mapped names/emails if speaker
    mapping has been completed for this meeting.
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    # Load speaker mapping if available
    from sqlalchemy import select  # noqa: PLC0415

    from app.modules.speakers.models import SpeakerMapping  # noqa: PLC0415

    mapping_rows = await db.execute(
        select(SpeakerMapping).where(SpeakerMapping.meeting_id == meeting_id)
    )
    speaker_map: dict[str, str] = {
        row.speaker_label: (row.mapped_email or row.speaker_label)
        for row in mapping_rows.scalars().all()
    }

    formatted = await get_formatted_transcript(db, meeting_id, speaker_map or None)
    speakers = await get_unique_speakers(db, meeting_id)

    return FormattedTranscriptResponse(
        meeting_id=meeting_id,
        formatted_text=formatted,
        total_segments=formatted.count("\n") + 1 if formatted else 0,
        speakers=speakers,
    )
