"""Pydantic V2 schemas for the speaker mapping module."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ── Unmapped speaker info (returned to frontend for the mapping modal) ─────────


class SpeakerSample(BaseModel):
    """A short quote from the transcript to help the organizer identify the speaker."""

    text: str
    start_time: float | None = None  # seconds


class UnmappedSpeaker(BaseModel):
    """One unidentified speaker label with sample quotes."""

    speaker_label: str
    samples: list[SpeakerSample] = Field(
        default_factory=list,
        description="Up to 3 representative transcript snippets for this speaker.",
    )


class UnmappedSpeakersResponse(BaseModel):
    """Response for GET /meetings/{id}/speakers/unmapped."""

    meeting_id: uuid.UUID
    unmapped: list[UnmappedSpeaker]
    total_speakers: int
    unmapped_count: int


# ── Mapping submission ─────────────────────────────────────────────────────────


class SpeakerMappingItem(BaseModel):
    """A single speaker-label → attendee-email mapping."""

    speaker_label: str = Field(..., min_length=1, max_length=50)
    email: EmailStr


class SubmitMappingsRequest(BaseModel):
    """Body for POST /meetings/{id}/speakers/mappings."""

    mappings: list[SpeakerMappingItem] = Field(..., min_length=1)


class MappingResult(BaseModel):
    """One resolved mapping row."""

    speaker_label: str
    mapped_email: str
    mapped_by: str


class SubmitMappingsResponse(BaseModel):
    """Response after saving mappings."""

    meeting_id: uuid.UUID
    saved: list[MappingResult]
    remaining_unmapped: int
    re_extraction_triggered: bool


# ── Existing mapping record ────────────────────────────────────────────────────


class SpeakerMappingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mapping_id: uuid.UUID
    meeting_id: uuid.UUID
    speaker_label: str
    mapped_email: str | None
    mapped_by: str
    created_at: datetime
