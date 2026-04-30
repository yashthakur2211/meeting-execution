"""Speaker mapping router.

Endpoints:
  GET  /meetings/{id}/speakers            — all current mappings for a meeting
  GET  /meetings/{id}/speakers/unmapped   — unmapped labels + sample quotes
  POST /meetings/{id}/speakers/mappings   — submit speaker → attendee mappings
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.meetings.service import assert_owner, get_meeting_or_404
from app.modules.speakers import service
from app.modules.speakers.schemas import (SpeakerMappingResponse,
                                          SubmitMappingsRequest,
                                          SubmitMappingsResponse,
                                          UnmappedSpeakersResponse)

router = APIRouter(prefix="/meetings/{meeting_id}/speakers", tags=["speakers"])
DbDep = Annotated[AsyncSession, Depends(get_db)]


@router.get("", response_model=list[SpeakerMappingResponse])
async def list_speaker_mappings(
    meeting_id: uuid.UUID,
    db: DbDep,
    current_user: CurrentUser,
) -> list[SpeakerMappingResponse]:
    """Return all speaker mappings for a meeting (mapped and unmapped)."""
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)
    mappings = await service.get_all_mappings(db, meeting_id)
    return [SpeakerMappingResponse.model_validate(m) for m in mappings]


@router.get("/unmapped", response_model=UnmappedSpeakersResponse)
async def get_unmapped_speakers(
    meeting_id: uuid.UUID,
    db: DbDep,
    current_user: CurrentUser,
) -> UnmappedSpeakersResponse:
    """Return speaker labels that haven't been mapped yet, with sample quotes.

    The frontend uses this to populate the SpeakerMappingModal dropdowns.
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    unmapped, total = await service.get_unmapped_speakers(db, meeting_id)

    return UnmappedSpeakersResponse(
        meeting_id=meeting_id,
        unmapped=unmapped,
        total_speakers=total,
        unmapped_count=len(unmapped),
    )


@router.post("/mappings", response_model=SubmitMappingsResponse)
async def submit_speaker_mappings(
    meeting_id: uuid.UUID,
    body: SubmitMappingsRequest,
    db: DbDep,
    current_user: CurrentUser,
) -> SubmitMappingsResponse:
    """Submit speaker → attendee email mappings.

    When all speakers are resolved, automatically triggers re-extraction
    (sets status back to PROCESSING and fires extract_tasks pipeline).
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)
    mapping_pairs = [(item.speaker_label, str(item.email)) for item in body.mappings]

    saved, remaining, re_triggered = await service.submit_mappings(
        db,
        meeting_id,
        mapping_pairs,
        mapped_by=str(current_user.user_id),
    )
    await db.commit()

    return SubmitMappingsResponse(
        meeting_id=meeting_id,
        saved=saved,
        remaining_unmapped=remaining,
        re_extraction_triggered=re_triggered,
    )
