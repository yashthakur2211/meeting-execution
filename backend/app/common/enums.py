"""All application-wide enumerations.

Using ``str, Enum`` so values serialise to plain strings in JSON responses
and are stored as VARCHAR in PostgreSQL without requiring a custom DB type.
"""

from enum import Enum


class MeetingStatus(str, Enum):
    """Lifecycle states of a meeting record."""

    PENDING = "pending"
    """Meeting created but no recording uploaded yet."""

    PROCESSING = "processing"
    """Recording uploaded; pipeline is running."""

    NEEDS_SPEAKER_MAPPING = "needs_speaker_mapping"
    """Transcription complete but speaker identities are unresolved."""

    NEEDS_REVIEW = "needs_review"
    """Tasks extracted; organizer must review and approve before emails are sent."""

    NEEDS_CONFIRMATION = "needs_confirmation"
    """One or more tasks have ambiguous ownership requiring manual resolution."""

    ACTIVE = "active"
    """Tasks approved and emails dispatched; meeting is being executed."""

    COMPLETED = "completed"
    """All tasks closed (done or cancelled)."""

    PROCESSING_FAILED = "processing_failed"
    """An unrecoverable error occurred during the AI pipeline."""

    CANCELLED = "cancelled"
    """User manually cancelled the pipeline before it completed."""


class TaskStatus(str, Enum):
    """Lifecycle states of a task extracted from a meeting."""

    PENDING_APPROVAL = "pending_approval"
    """Task extracted by AI; awaiting organiser review."""

    NEEDS_CONFIRMATION = "needs_confirmation"
    """Low-confidence task; owner must be confirmed before sending emails."""

    APPROVED = "approved"
    """Organiser approved; ready to dispatch."""

    ACTIVE = "active"
    """Email dispatched to assignee; awaiting completion."""

    DONE = "done"
    """Assignee marked the task as complete."""

    DONE_PENDING_REVIEW = "done_pending_review"
    """Assignee submitted proof of completion; awaiting organizer review."""

    BLOCKED = "blocked"
    """Assignee is unable to proceed; comment required."""

    CANCELLED = "cancelled"
    """Task dismissed by organiser."""


class AttendanceSource(str, Enum):
    """How an attendance record was created."""

    CALENDAR_INVITE = "calendar_invite"
    """Parsed from an uploaded .ics calendar invite."""

    MANUAL_ENTRY = "manual_entry"
    """Entered manually by the organiser during meeting setup."""

    SPEAKER_DIARIZATION = "speaker_diarization"
    """Inferred from speaker diarization when no attendee list was provided."""


class OwnerReason(str, Enum):
    """Why the AI assigned a task to a particular person."""

    EXPLICIT_MENTION = "explicit_mention"
    """E.g. 'John will prepare the report by Friday.'"""

    LINGUISTIC_CUE = "linguistic_cue"
    """E.g. 'I'll handle that.' (speaker is the owner)."""

    CONTEXT_INFERENCE = "context_inference"
    """Speaker discussed the topic most; inferred as likely owner."""

    AMBIGUOUS = "ambiguous"
    """No clear owner; flagged for manual confirmation."""


class MeetingType(str, Enum):
    """How the meeting audio was captured."""

    UPLOADED = "uploaded"
    """Audio/video file uploaded directly by the user."""

    LIVE_BOT = "live_bot"
    """Bot joined the live meeting to capture audio (future feature)."""


class UserRole(str, Enum):
    """Role of a user within the platform."""

    ORGANIZER = "organizer"
    """Can create meetings, review tasks, and send emails."""

    MEMBER = "member"
    """Can view and update tasks assigned to them."""
