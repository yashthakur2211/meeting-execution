"""SQLAlchemy ORM models for the calendar integration module.

Tables created in migration 006_calendar_integration:
  connected_accounts     — OAuth tokens per provider per user
  calendar_events        — normalised events fetched from Google / Microsoft
  calendar_participants  — attendees for each calendar event
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ConnectedAccount(Base):
    __tablename__ = "connected_accounts"

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # "google" | "microsoft"
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    # sub / oid from provider's identity token
    provider_user_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # email address reported by the provider
    provider_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Fernet-encrypted tokens
    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # space-separated scope string as returned by provider
    scopes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Prevent duplicate connections for the same user+provider+email
    __table_args__ = (
        UniqueConstraint(
            "user_id", "provider", "provider_email", name="uq_connected_accounts"
        ),
    )

    events: Mapped[list["CalendarEvent"]] = relationship(
        "CalendarEvent", back_populates="account", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<ConnectedAccount {self.provider}:{self.provider_email} user={self.user_id}>"


class CalendarEvent(Base):
    __tablename__ = "calendar_events"

    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("connected_accounts.account_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Provider's opaque event ID — used for deduplication
    external_event_id: Mapped[str] = mapped_column(String(500), nullable=False)
    # "google" | "microsoft"
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Google Meet link, Teams joinUrl, etc.
    meeting_link: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    organizer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    organizer_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # "confirmed" | "cancelled" | "tentative"
    status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # True once end_time has passed
    is_completed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    # True once tasks have been extracted for this event
    processed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Set when this calendar event is linked to a platform Meeting record
    linked_meeting_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("meetings.meeting_id", ondelete="SET NULL"),
        nullable=True,
    )
    last_synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        UniqueConstraint(
            "account_id", "external_event_id", name="uq_calendar_events_external"
        ),
    )

    account: Mapped["ConnectedAccount"] = relationship(
        "ConnectedAccount", back_populates="events"
    )
    participants: Mapped[list["CalendarParticipant"]] = relationship(
        "CalendarParticipant",
        back_populates="event",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<CalendarEvent {self.platform}:{self.external_event_id[:20]} title={self.title!r}>"


class CalendarParticipant(Base):
    __tablename__ = "calendar_participants"

    participant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("calendar_events.event_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # "accepted" | "declined" | "tentative" | "needsAction" | "none"
    response_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_organizer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    event: Mapped["CalendarEvent"] = relationship(
        "CalendarEvent", back_populates="participants"
    )

    def __repr__(self) -> str:
        return f"<CalendarParticipant {self.email} event={self.event_id}>"
