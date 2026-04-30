"""Pydantic V2 schemas for transcript endpoints."""

import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class TranscriptSegmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    segment_id: uuid.UUID
    meeting_id: uuid.UUID
    speaker_label: str
    text: str
    start_time: Decimal | None
    end_time: Decimal | None


class TranscriptListResponse(BaseModel):
    """Paginated list of transcript segments."""

    items: list[TranscriptSegmentResponse]
    total: int
    page: int
    page_size: int


class FormattedTranscriptResponse(BaseModel):
    """Full transcript as a single formatted string for display or LLM consumption."""

    meeting_id: uuid.UUID
    formatted_text: str
    total_segments: int
    speakers: list[str]
