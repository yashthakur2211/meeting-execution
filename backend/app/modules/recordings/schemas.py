"""Pydantic V2 schemas for recordings."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RecordingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recording_id: uuid.UUID
    meeting_id: uuid.UUID
    blob_url: str
    duration_seconds: int | None
    format: str | None
    created_at: datetime


class UploadResponse(BaseModel):
    """Returned immediately after a recording upload is accepted."""

    meeting_id: uuid.UUID
    recording_id: uuid.UUID
    status: str = "processing"
    message: str = "Recording uploaded. Processing will begin shortly."
