"""Immutable application-wide constants."""

# ── Task confidence thresholds ─────────────────────────────────────────────────
CONFIDENCE_THRESHOLD: float = 0.6
"""Tasks with confidence >= this are auto-approved candidates."""

NEEDS_CONFIRMATION_THRESHOLD: float = 0.4
"""Tasks with confidence < this are flagged as needing manual confirmation."""

# ── File upload limits ─────────────────────────────────────────────────────────
MAX_AUDIO_SIZE_MB: int = 500
MAX_AUDIO_SIZE_BYTES: int = MAX_AUDIO_SIZE_MB * 1024 * 1024

SUPPORTED_AUDIO_FORMATS: list[str] = [".mp3", ".mp4", ".m4a", ".wav", ".webm"]

MAX_TRANSCRIPT_SIZE_MB: int = 10
MAX_TRANSCRIPT_SIZE_BYTES: int = MAX_TRANSCRIPT_SIZE_MB * 1024 * 1024

SUPPORTED_TRANSCRIPT_FORMATS: list[str] = [".txt", ".vtt", ".srt", ".docx", ".pdf"]

# ── Token expiry ───────────────────────────────────────────────────────────────
TASK_TOKEN_EXPIRY_DAYS: int = 7

# ── Reminder schedule ─────────────────────────────────────────────────────────
REMINDER_DAYS_BEFORE: list[int] = [3, 1]
"""Send reminder emails this many days before the due date."""

# ── Speaker mapping timeouts ───────────────────────────────────────────────────
SPEAKER_MAPPING_TIMEOUT_HOURS: int = 24
"""Send reminder to organizer if speaker mapping is not completed within this time."""

AUTO_PROCEED_HOURS: int = 72
"""Auto-proceed with generic speaker labels (Speaker 1, Speaker 2) after this many hours."""

# ── Transcript processing ──────────────────────────────────────────────────────
MAX_TRANSCRIPT_TOKENS: int = 12_000
"""Split transcript into chunks if estimated token count exceeds this."""

TRANSCRIPT_CHUNK_OVERLAP_TURNS: int = 2
"""Number of speaker turns to overlap between chunks for context continuity."""

# ── Celery queues ──────────────────────────────────────────────────────────────
QUEUE_PIPELINE: str = "pipeline"
QUEUE_EMAIL: str = "email"
QUEUE_DEFAULT: str = "celery"

# ── Meeting processing polling ─────────────────────────────────────────────────
BATCH_TRANSCRIPTION_POLL_SECONDS: int = 5
"""Interval to poll Azure Batch Transcription API for completion."""
