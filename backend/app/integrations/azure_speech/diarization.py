"""Parse and clean up Azure Speech diarization results.

Azure returns one ``SpeechRecognitionResult`` per utterance. This module:
1. Converts SDK result objects → ``DiarizedSegment`` dataclasses.
2. Merges consecutive segments from the same speaker within a gap threshold.
3. Normalises speaker labels to a consistent "Speaker_N" format.
"""

from app.core.logging import get_logger
from app.integrations.azure_speech.schemas import (DiarizedSegment,
                                                   TranscriptionResult)

log = get_logger(__name__)

# Merge same-speaker segments that are closer than this (milliseconds)
_MERGE_GAP_MS: float = 500.0


def parse_diarization_result(
    recognition_results: list[dict],
) -> TranscriptionResult:
    """Convert raw Azure SDK result dicts to a ``TranscriptionResult``.

    Args:
        recognition_results: List of dicts with keys:
            ``speaker_id``, ``text``, ``offset`` (100-ns ticks), ``duration`` (100-ns ticks).
            Azure uses 100-nanosecond ticks for offsets — we convert to ms here.

    Returns:
        ``TranscriptionResult`` with merged, normalised segments.
    """
    raw_segments: list[DiarizedSegment] = []

    for r in recognition_results:
        # Azure batch API returns speaker as an int; coerce to str for normalisation.
        _spk = r.get("speaker_id") or r.get("speaker")
        speaker_raw = str(_spk) if _spk is not None else "Unknown"
        text = (r.get("text") or r.get("display_text") or "").strip()
        if not text:
            continue

        # Azure offset/duration are in 100-ns ticks → convert to ms
        offset_ticks: int = r.get("offset", 0)
        duration_ticks: int = r.get("duration", 0)
        start_ms = offset_ticks / 10_000.0
        end_ms = start_ms + (duration_ticks / 10_000.0)

        raw_segments.append(
            DiarizedSegment(
                speaker_label=_normalise_label(speaker_raw),
                text=text,
                start_ms=start_ms,
                end_ms=end_ms,
            )
        )

    # Sort by start time in case Azure returns out-of-order results
    raw_segments.sort(key=lambda s: s.start_ms)

    merged = _merge_consecutive(raw_segments, gap_ms=_MERGE_GAP_MS)

    unique_speakers = {s.speaker_label for s in merged}
    duration = merged[-1].end_seconds if merged else 0.0

    log.info(
        "diarization.parsed",
        raw_count=len(raw_segments),
        merged_count=len(merged),
        speakers=sorted(unique_speakers),
    )

    return TranscriptionResult(
        segments=merged,
        total_speakers=len(unique_speakers),
        duration_seconds=duration,
    )


def _normalise_label(raw: str) -> str:
    """Normalise Azure speaker IDs to "Speaker_N" format.

    Azure returns labels like "Guest-1", "GuestSpeaker-2", "SPEAKER_00".
    We extract the trailing number and reformat for consistency.
    """
    import re  # noqa: PLC0415

    match = re.search(r"(\d+)$", raw)
    if match:
        return f"Speaker_{match.group(1)}"
    # Fallback: sanitise the raw label
    safe = re.sub(r"[^A-Za-z0-9_]", "_", raw)
    return safe or "Speaker_0"


def _merge_consecutive(
    segments: list[DiarizedSegment],
    gap_ms: float,
) -> list[DiarizedSegment]:
    """Merge adjacent segments from the same speaker within *gap_ms*.

    Example: if Speaker_1 says "Hello" at t=0–1s and "world" at t=1.2s,
    and gap_ms=500, they are merged into "Hello world" (t=0–1.2s).
    """
    if not segments:
        return []

    merged: list[DiarizedSegment] = [segments[0]]

    for seg in segments[1:]:
        prev = merged[-1]
        gap = seg.start_ms - prev.end_ms
        same_speaker = seg.speaker_label == prev.speaker_label

        if same_speaker and gap <= gap_ms:
            # Extend previous segment
            merged[-1] = DiarizedSegment(
                speaker_label=prev.speaker_label,
                text=f"{prev.text} {seg.text}",
                start_ms=prev.start_ms,
                end_ms=seg.end_ms,
            )
        else:
            merged.append(seg)

    return merged
