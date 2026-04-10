"""TranscriptSegment ORM model — one row per diarized speech turn."""

import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    segment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("meetings.meeting_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    speaker_label: Mapped[str] = mapped_column(String(50), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    start_time: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    end_time: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)

    def __repr__(self) -> str:
        return (
            f"<Segment id={self.segment_id} "
            f"speaker={self.speaker_label!r} "
            f"start={self.start_time}>"
        )
