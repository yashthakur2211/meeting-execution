"""Internal data-transfer objects for Azure Speech results.

These are integration-layer types — they never leave the backend boundary.
DB models are stored in modules/transcripts/models.py.
"""

from dataclasses import dataclass, field


@dataclass
class DiarizedSegment:
    """A single diarized speech segment returned by Azure STT."""

    speaker_label: str    # e.g. "Guest-1", "Guest-2"
    text: str
    start_ms: float       # milliseconds from beginning of audio
    end_ms: float

    @property
    def start_seconds(self) -> float:
        return self.start_ms / 1000.0

    @property
    def end_seconds(self) -> float:
        return self.end_ms / 1000.0

    @property
    def duration_ms(self) -> float:
        return self.end_ms - self.start_ms


@dataclass
class TranscriptionResult:
    """Aggregated result from a full transcription job."""

    segments: list[DiarizedSegment] = field(default_factory=list)
    detected_language: str = "en-US"
    total_speakers: int = 0
    duration_seconds: float = 0.0

    @property
    def speaker_labels(self) -> list[str]:
        """Unique speaker labels in order of first appearance."""
        seen: list[str] = []
        for seg in self.segments:
            if seg.speaker_label not in seen:
                seen.append(seg.speaker_label)
        return seen
