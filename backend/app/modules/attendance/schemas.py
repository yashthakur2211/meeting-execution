"""Pydantic V2 schemas for attendance."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr

from app.common.enums import AttendanceSource


class AttendeeCreate(BaseModel):
    name: str | None = None
    email: EmailStr
    source: AttendanceSource = AttendanceSource.MANUAL_ENTRY


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attendance_id: uuid.UUID
    meeting_id: uuid.UUID
    name: str | None
    email: str
    source: AttendanceSource
    attended: bool
    created_at: datetime


class AttendanceListResponse(BaseModel):
    items: list[AttendanceResponse]
    total: int
