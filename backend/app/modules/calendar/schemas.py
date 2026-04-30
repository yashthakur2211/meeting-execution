"""Pydantic V2 schemas for the calendar integration endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ConnectedAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: uuid.UUID
    provider: str
    provider_email: str | None
    is_active: bool
    scopes: str | None
    created_at: datetime


class CalendarParticipantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    participant_id: uuid.UUID
    email: str | None
    name: str | None
    response_status: str | None
    is_organizer: bool


class CalendarEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: uuid.UUID
    account_id: uuid.UUID
    external_event_id: str
    platform: str
    title: str | None
    description: str | None
    start_time: datetime
    end_time: datetime
    meeting_link: str | None
    organizer_email: str | None
    organizer_name: str | None
    status: str | None
    is_completed: bool
    processed: bool
    linked_meeting_id: uuid.UUID | None
    last_synced_at: datetime
    participants: list[CalendarParticipantResponse] = []


class CalendarEventListResponse(BaseModel):
    items: list[CalendarEventResponse]
    total: int
    page: int
    page_size: int
    upcoming_count: int
    past_count: int


class CalendarAuthUrlResponse(BaseModel):
    auth_url: str
    provider: str


class SyncResultResponse(BaseModel):
    synced_accounts: int
    new_events: int
    updated_events: int
    completed_detected: int


class ProcessEventResponse(BaseModel):
    event_id: uuid.UUID
    meeting_id: uuid.UUID
    message: str
