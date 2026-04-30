"""SQLAlchemy ORM models for tasks, task updates, and secure task tokens."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Task(Base):
    __tablename__ = "tasks"

    task_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("meetings.meeting_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    assignee_email: Mapped[str | None] = mapped_column(String(255), index=True)
    assignee_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.user_id", ondelete="SET NULL"),
    )
    due_date: Mapped[date | None] = mapped_column(Date, index=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    owner_reason: Mapped[str | None] = mapped_column(String(50))
    priority: Mapped[str | None] = mapped_column(String(10))  # High | Medium | Low
    context: Mapped[str | None] = mapped_column(Text)  # why this task exists
    # Follow-up fields (task_type = 'follow_up')
    task_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="task", index=True
    )
    trigger_type: Mapped[str | None] = mapped_column(String(10))  # 'date' | 'event'
    trigger_condition: Mapped[str | None] = mapped_column(
        Text
    )  # "After client responds"
    expected_outcome: Mapped[str | None] = mapped_column(Text)  # what "done" looks like
    source_segment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transcript_segments.segment_id", ondelete="SET NULL"),
    )
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="pending_approval",
        index=True,
    )
    is_overdue: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Proof-of-completion fields (follow_up tasks)
    proof_text: Mapped[str | None] = mapped_column(Text)
    proof_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Scheduling metadata
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.user_id", ondelete="SET NULL"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    # relationships
    updates: Mapped[list[TaskUpdate]] = relationship(
        "TaskUpdate", back_populates="task", cascade="all, delete-orphan"
    )
    tokens: Mapped[list[SecureTaskToken]] = relationship(
        "SecureTaskToken", back_populates="task", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<Task task_id={self.task_id} status={self.status!r} "
            f"assignee={self.assignee_email!r}>"
        )


class TaskUpdate(Base):
    __tablename__ = "task_updates"

    update_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tasks.task_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    old_status: Mapped[str | None] = mapped_column(String(50))
    new_status: Mapped[str] = mapped_column(String(50), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[str | None] = mapped_column(String(255))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    task: Mapped[Task] = relationship("Task", back_populates="updates")

    def __repr__(self) -> str:
        return (
            f"<TaskUpdate update_id={self.update_id} "
            f"task_id={self.task_id} {self.old_status!r}→{self.new_status!r}>"
        )


class SecureTaskToken(Base):
    __tablename__ = "secure_task_tokens"

    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tasks.task_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    is_revoked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    task: Mapped[Task] = relationship("Task", back_populates="tokens")

    def __repr__(self) -> str:
        return (
            f"<SecureTaskToken task_id={self.task_id} "
            f"expires_at={self.expires_at} revoked={self.is_revoked}>"
        )
