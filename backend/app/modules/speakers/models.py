"""SpeakerMapping ORM model — links diarization labels to real people."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SpeakerMapping(Base):
    __tablename__ = "speaker_mapping"

    mapping_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("meetings.meeting_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    speaker_label: Mapped[str] = mapped_column(String(50), nullable=False)
    mapped_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mapped_by: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="manual"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        UniqueConstraint(
            "meeting_id", "speaker_label", name="uq_speaker_mapping_meeting_label"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<SpeakerMapping {self.speaker_label!r} → {self.mapped_email!r} "
            f"meeting={self.meeting_id}>"
        )
