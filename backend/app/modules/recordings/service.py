"""Recording business logic."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.recordings.models import Recording


async def create_recording(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    blob_url: str,
    file_format: str,
) -> Recording:
    recording = Recording(
        meeting_id=meeting_id,
        blob_url=blob_url,
        format=file_format,
    )
    db.add(recording)
    await db.flush()
    await db.refresh(recording)
    return recording


async def get_recording_by_meeting(
    db: AsyncSession, meeting_id: uuid.UUID
) -> Recording | None:
    result = await db.execute(
        select(Recording).where(Recording.meeting_id == meeting_id)
    )
    return result.scalar_one_or_none()
