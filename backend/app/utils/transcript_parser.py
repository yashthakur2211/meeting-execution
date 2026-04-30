"""Transcript file parser — .txt, .vtt, .srt, .docx, .pdf → list[DiarizedSegment].

Supports:
- Plain text (.txt): two formats are auto-detected:
    INLINE  — each line is "Name: text" or "[Name] text" (e.g. Otter exports)
    BLOCK   — speaker on its own line, optional timestamp line, then speech text
              (e.g. Teams, Zoom, Google Meet exports)
- WebVTT (.vtt): <v Name> voice tags extracted as speaker labels.
  Cues without voice tags fall back to "Name: text" pattern, then "Speaker 1".
- SubRip (.srt): sequence→timestamp→text blocks.
  Speaker detected from "[Name]" or "Name:" prefix in cue text.
- Word document (.docx): paragraphs + table cells parsed; same speaker detection as .txt.
- PDF (.pdf): text extracted page-by-page; same speaker detection as .txt.
"""

import re

from app.integrations.azure_speech.schemas import DiarizedSegment

# ── Shared constants ───────────────────────────────────────────────────────────

_TXT_SPEAKER_PATTERNS = [
    re.compile(r"^\[([^\]]{1,60})\]\s+(.+)$"),  # [Name] text
    re.compile(r"^([^:\n]{1,60}):\s+(.+)$"),  # Name: text
    re.compile(r"^([^-\n]{1,60})\s+-\s+(.+)$"),  # Name - text
]

# Matches lines that are purely timestamps / date-times with no speech content.
# Examples: "10:23 AM", "0:01:23", "00:01:23.456", "10:23", "2024-04-09 10:23"
_TS_ONLY = re.compile(
    r"^\[?"
    r"(?:\d{4}-\d{2}-\d{2}\s+)?"  # optional date prefix
    r"\d{1,2}:\d{2}(:\d{2})?"  # H:MM or H:MM:SS
    r"([.,]\d+)?"  # optional sub-seconds
    r"(\s*[AP]M)?"  # optional AM/PM
    r"\]?\s*$",
    re.IGNORECASE,
)

# Speaker-name-only line: ≤ 6 words, may have trailing time or role in parens.
# Matches "Neha Sharma", "Neha Sharma (Presenter)", "John 10:23 AM", etc.
_SPEAKER_LINE = re.compile(
    r"^([A-Za-z][^\n]{0,59?}?)"  # name part (non-greedy)
    r"(?:\s+\(.*?\))?"  # optional (Role)
    r"(?:\s+\d{1,2}:\d{2}.*)?$",  # optional trailing time
)


# ── Teams channel transcript patterns ─────────────────────────────────────────
# In Teams exports the meeting/channel name is used as the speaker label for every
# block, while the real speaker is announced inside the content as "Name M:SS".

# Matches "Rajesh Kumar Gupta 0:04" / "Jeremy Stensland 1:12" — speaker change lines.
_EMBEDDED_SPEAKER_LINE = re.compile(
    r"^([A-Za-z][A-Za-z\s.\-\']{1,59})\s+\d{1,2}:\d{2}(:\d{2})?\s*$"
)

# Matches system messages like "Hrdyansh Dev Gautam started transcription".
_TEAMS_SYSTEM_LINE = re.compile(
    r"^[A-Za-z][A-Za-z\s.\-\']{1,59}\s+(?:started|joined|left|stopped|enabled|disabled)\s+\w",
    re.IGNORECASE,
)

# Matches duration-only lines like "30m 36s" or "1h 30m 36s".
_DURATION_LINE = re.compile(r"^\d+[hm]\s+\d+[ms](?:\s+\d+s)?\s*$", re.IGNORECASE)

# Matches date-header lines like "13 April 2026, 02:03pm".
_DATE_HEADER_LINE = re.compile(r"^\d{1,2}\s+[A-Za-z]{3,}\s+\d{4}", re.IGNORECASE)


# ── Format detection ───────────────────────────────────────────────────────────


def _is_inline_format(non_empty_lines: list[str]) -> bool:
    """Return True when the transcript is 'Name: text' inline format.

    We consider it inline when ≥ 25 % of lines already carry a recognisable
    speaker prefix whose payload is *not* a bare timestamp.  Below that
    threshold the file is treated as block format.
    """
    if not non_empty_lines:
        return False

    inline = 0
    for line in non_empty_lines:
        for pat in _TXT_SPEAKER_PATTERNS:
            m = pat.match(line)
            if m:
                candidate = m.group(1).strip()
                payload = m.group(2).strip()
                if len(candidate.split()) <= 6 and not _TS_ONLY.match(payload):
                    inline += 1
                    break

    return (inline / len(non_empty_lines)) >= 0.25


# ── Speaker extraction helpers ─────────────────────────────────────────────────


def _extract_speaker_from_line(line: str) -> str | None:
    """Try to read a speaker name from a single line.

    Used for the first line of a block.  Returns the name, or None.
    """
    # Pattern-based: [Name] / Name: / Name -
    for pat in _TXT_SPEAKER_PATTERNS:
        m = pat.match(line)
        if m:
            candidate = m.group(1).strip()
            if len(candidate.split()) <= 6:
                return candidate

    # Bare name line: short (≤ 6 words), possibly with trailing role/timestamp
    # Strip trailing time and role annotations before checking word count.
    stripped = re.sub(r"\s+\(.*?\)\s*$", "", line)  # remove (Role)
    stripped = re.sub(r"\s+\d{1,2}:\d{2}.*$", "", stripped)  # remove trailing time
    stripped = stripped.strip()
    if stripped and len(stripped.split()) <= 6 and not _TS_ONLY.match(stripped):
        return stripped

    return None


# ── Plain text (.txt) ──────────────────────────────────────────────────────────


def parse_txt(content: str) -> list[DiarizedSegment]:
    """Parse a plain-text transcript into DiarizedSegments.

    Auto-detects two common formats:

    INLINE (e.g. Otter.ai, manual transcripts):
        John: Hello everyone, let's start.
        Sarah: Thanks for having me.

    BLOCK (e.g. Teams, Zoom, Google Meet text exports):
        John Smith   10:23 AM
        Hello everyone, let's start.

        Sarah Jones
        00:00:45
        Thanks for having me.

    Synthetic timestamps are assigned (5 s per segment, 0-based).
    """
    raw_lines = content.splitlines()
    non_empty = [ln.strip() for ln in raw_lines if ln.strip()]

    if not non_empty:
        return []

    if _is_inline_format(non_empty):
        return _parse_inline(non_empty)
    else:
        return _parse_blocks(raw_lines)


def _parse_inline(lines: list[str]) -> list[DiarizedSegment]:
    """Line-by-line inline parser: each line is one segment."""
    segments: list[DiarizedSegment] = []
    seq = 0
    for line in lines:
        speaker = "Speaker 1"
        text = line
        for pat in _TXT_SPEAKER_PATTERNS:
            m = pat.match(line)
            if m:
                candidate = m.group(1).strip()
                if len(candidate.split()) <= 6:
                    speaker = candidate
                    text = m.group(2).strip()
                    break
        if not text:
            continue
        start_ms = seq * 5_000.0
        segments.append(
            DiarizedSegment(
                speaker_label=speaker,
                text=text,
                start_ms=start_ms,
                end_ms=start_ms + 5_000.0,
            )
        )
        seq += 1
    return segments


def _parse_teams_channel_blocks(
    blocks: list[list[str]], channel_label: str
) -> list[DiarizedSegment]:
    """Parse Teams channel transcripts where the meeting/channel name is the speaker.

    In this export format every block has the channel name as its "speaker" label.
    Real speaker changes are embedded in content as "Name M:SS" lines.
    """
    segments: list[DiarizedSegment] = []
    seq = 0
    current_speaker = "Speaker 1"

    for block in blocks:
        for raw_line in block:
            line = raw_line.strip()
            if not line:
                continue
            if _TS_ONLY.match(line):
                continue
            if line.lower() == channel_label.lower():
                continue
            if _DURATION_LINE.match(line):
                continue
            if _DATE_HEADER_LINE.match(line):
                continue
            if _TEAMS_SYSTEM_LINE.match(line):
                continue

            # Speaker change indicator: "Rajesh Kumar Gupta 0:04"
            m = _EMBEDDED_SPEAKER_LINE.match(line)
            if m:
                candidate = m.group(1).strip()
                if len(candidate.split()) <= 6:
                    current_speaker = candidate
                continue

            # Real speech content
            start_ms = seq * 5_000.0
            segments.append(
                DiarizedSegment(
                    speaker_label=current_speaker,
                    text=line,
                    start_ms=start_ms,
                    end_ms=start_ms + 5_000.0,
                )
            )
            seq += 1

    return segments


def _parse_blocks(lines: list[str]) -> list[DiarizedSegment]:
    """Block-aware parser.

    Splits on blank lines.  Within each block:
      - The first non-timestamp, non-empty line is tested as a speaker name.
      - Subsequent lines (after skipping pure-timestamp lines) are the speech text.
    If no speaker is detected the previous block's speaker carries forward,
    allowing multi-paragraph turns.
    """
    # Build blocks from blank-line-separated groups
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        s = line.strip()
        if not s:
            if current:
                blocks.append(current)
                current = []
        else:
            current.append(s)
    if current:
        blocks.append(current)

    # ── Teams channel format detection ────────────────────────────────────────
    # Signal: one label fills ≥80 % of blocks as "speaker" AND embedded
    # "Name M:SS" speaker-change lines exist in the content.
    if len(blocks) >= 3:
        from collections import Counter as _Counter  # noqa: PLC0415

        first_labels: list[str] = []
        for block in blocks:
            first_non_meta = next(
                (
                    ln
                    for ln in block
                    if not _TS_ONLY.match(ln)
                    and not _DURATION_LINE.match(ln)
                    and not _DATE_HEADER_LINE.match(ln)
                ),
                None,
            )
            if first_non_meta:
                lbl = _extract_speaker_from_line(first_non_meta)
                if lbl:
                    first_labels.append(lbl)

        if first_labels:
            dominant, dom_count = _Counter(first_labels).most_common(1)[0]
            if dom_count / max(len(blocks), 1) >= 0.8:
                embedded = sum(
                    1
                    for blk in blocks
                    for ln in blk
                    if _EMBEDDED_SPEAKER_LINE.match(ln.strip())
                )
                if embedded >= 2:
                    return _parse_teams_channel_blocks(blocks, dominant)
    # ── End Teams detection ────────────────────────────────────────────────────

    segments: list[DiarizedSegment] = []
    seq = 0
    last_spk = "Speaker 1"

    for block in blocks:
        speaker = None
        text_lines: list[str] = []

        # Try to identify speaker from first line
        first = block[0]
        detected = _extract_speaker_from_line(first)

        if detected:
            speaker = detected
            # Remaining lines after the speaker line — skip pure-timestamp lines
            rest = block[1:]
            text_lines = [ln for ln in rest if not _TS_ONLY.match(ln)]
        else:
            # First line is not a speaker — could be a continuation paragraph
            # or an unlabeled segment.  Keep last speaker.
            text_lines = [ln for ln in block if not _TS_ONLY.match(ln)]

        # Resolve speaker
        if speaker:
            last_spk = speaker
        spk = last_spk

        for tline in text_lines:
            if not tline:
                continue
            start_ms = seq * 5_000.0
            segments.append(
                DiarizedSegment(
                    speaker_label=spk,
                    text=tline,
                    start_ms=start_ms,
                    end_ms=start_ms + 5_000.0,
                )
            )
            seq += 1

    return segments


# ── Timestamp helpers ──────────────────────────────────────────────────────────


def _ts_to_ms(ts: str) -> float:
    """Convert VTT (HH:MM:SS.mmm or MM:SS.mmm) or SRT (HH:MM:SS,mmm) to ms."""
    ts = ts.replace(",", ".")
    parts = ts.split(":")
    if len(parts) == 3:
        h, m, s = parts
        return (int(h) * 3600 + int(m) * 60 + float(s)) * 1000.0
    m, s = parts
    return (int(m) * 60 + float(s)) * 1000.0


# ── WebVTT (.vtt) ──────────────────────────────────────────────────────────────

_VTT_TS = re.compile(
    r"(\d{1,2}:\d{1,2}:\d{2}[.,]\d+|\d{1,2}:\d{2}[.,]\d+)"
    r"\s*-->\s*"
    r"(\d{1,2}:\d{1,2}:\d{2}[.,]\d+|\d{1,2}:\d{2}[.,]\d+)"
)
_VTT_VOICE = re.compile(r"<v\s+([^>]+)>")
_HTML_TAG = re.compile(r"<[^>]+>")


def parse_vtt(content: str) -> list[DiarizedSegment]:
    """Parse a WebVTT (.vtt) transcript into DiarizedSegments.

    Speaker resolution order:
    1. <v Name> voice tag  →  exact speaker name
    2. "Name: text" prefix in the cue body  →  inline pattern
    3. Fallback: "Speaker 1"
    """
    segments: list[DiarizedSegment] = []

    for block in re.split(r"\n{2,}", content.strip()):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue

        # Skip WEBVTT header, NOTE, STYLE, REGION blocks
        first = lines[0].strip().upper()
        if first.startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue

        # Find the timestamp line
        ts_match = None
        ts_idx = 0
        for idx, line in enumerate(lines):
            m = _VTT_TS.search(line)
            if m:
                ts_match = m
                ts_idx = idx
                break
        if ts_match is None:
            continue

        start_ms = _ts_to_ms(ts_match.group(1))
        end_ms = _ts_to_ms(ts_match.group(2))

        cue_text = " ".join(lines[ts_idx + 1 :]).strip()
        if not cue_text:
            continue

        # 1. Try <v Name> voice tag
        voice_m = _VTT_VOICE.search(cue_text)
        if voice_m:
            speaker = voice_m.group(1).strip()
            clean = _HTML_TAG.sub("", cue_text).strip()
        else:
            # 2. Strip HTML, then check for inline "Name: text" pattern
            clean = _HTML_TAG.sub("", cue_text).strip()
            speaker = "Speaker 1"
            for pat in _TXT_SPEAKER_PATTERNS:
                m2 = pat.match(clean)
                if m2:
                    candidate = m2.group(1).strip()
                    if len(candidate.split()) <= 6:
                        speaker = candidate
                        clean = m2.group(2).strip()
                        break

        if not clean:
            continue

        segments.append(
            DiarizedSegment(
                speaker_label=speaker,
                text=clean,
                start_ms=start_ms,
                end_ms=end_ms,
            )
        )

    return segments


# ── SubRip (.srt) ──────────────────────────────────────────────────────────────

_SRT_TS = re.compile(r"(\d{1,2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{1,2}:\d{2}:\d{2},\d{3})")
_SRT_SPEAKER_PATTERNS = [
    re.compile(r"^\[([^\]]{1,60})\]\s+(.+)$"),
    re.compile(r"^([^:\n]{1,60}):\s{1,4}(.+)$"),
]


def parse_srt(content: str) -> list[DiarizedSegment]:
    """Parse a SubRip (.srt) transcript into DiarizedSegments."""
    segments: list[DiarizedSegment] = []

    for block in re.split(r"\n{2,}", content.strip()):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 3:
            continue

        ts_m = _SRT_TS.search(lines[1])
        if not ts_m:
            continue

        start_ms = _ts_to_ms(ts_m.group(1))
        end_ms = _ts_to_ms(ts_m.group(2))

        full_text = " ".join(lines[2:]).strip()
        if not full_text:
            continue

        speaker = "Speaker 1"
        clean = full_text
        for pattern in _SRT_SPEAKER_PATTERNS:
            m = pattern.match(full_text)
            if m:
                candidate = m.group(1).strip()
                if len(candidate.split()) <= 6:
                    speaker = candidate
                    clean = m.group(2).strip()
                    break

        segments.append(
            DiarizedSegment(
                speaker_label=speaker,
                text=clean,
                start_ms=start_ms,
                end_ms=end_ms,
            )
        )

    return segments


# ── Word document (.docx) ──────────────────────────────────────────────────────


def parse_docx(content_bytes: bytes) -> list[DiarizedSegment]:
    """Parse a Word document (.docx) into DiarizedSegments.

    Extracts text from both paragraphs and table cells (tables are common in
    meeting transcript documents).  Speaker labels are detected from the same
    prefix patterns as .txt.  Timestamps are synthetic.
    """
    import io  # noqa: PLC0415

    from docx import Document  # noqa: PLC0415
    from docx.table import Table  # noqa: PLC0415
    from docx.text.paragraph import Paragraph  # noqa: PLC0415

    doc = Document(io.BytesIO(content_bytes))
    lines: list[str] = []

    def _collect(element) -> None:  # type: ignore[no-untyped-def]
        """Walk body elements in document order (paragraphs + table cells)."""
        if isinstance(element, Paragraph):
            text = element.text.strip()
            if text:
                lines.append(text)
        elif isinstance(element, Table):
            for row in element.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    lines.append(": ".join(cells) if len(cells) >= 2 else cells[0])

    for block in doc.element.body:
        tag = block.tag.split("}")[-1] if "}" in block.tag else block.tag
        if tag == "p":
            _collect(Paragraph(block, doc))
        elif tag == "tbl":
            _collect(Table(block, doc))

    return parse_txt("\n".join(lines))


# ── PDF (.pdf) ─────────────────────────────────────────────────────────────────


def parse_pdf(content_bytes: bytes) -> list[DiarizedSegment]:
    """Parse a PDF transcript into DiarizedSegments.

    Text is extracted page by page and joined; speaker labels are detected
    from the same prefix patterns as .txt.  Timestamps are synthetic.
    """
    import io  # noqa: PLC0415

    from pypdf import PdfReader  # noqa: PLC0415

    reader = PdfReader(io.BytesIO(content_bytes))
    lines: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        lines.extend(text.splitlines())

    synthetic_content = "\n".join(ln for ln in lines if ln.strip())
    return parse_txt(synthetic_content)


# ── Public entry point ─────────────────────────────────────────────────────────


def parse_transcript_file(filename: str, content_bytes: bytes) -> list[DiarizedSegment]:
    """Dispatch to the correct parser based on the file extension.

    Args:
        filename: Original filename (used for extension detection only).
        content_bytes: Raw file content.

    Returns:
        Ordered list of :class:`DiarizedSegment` objects ready for
        ``save_segments()``.
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext == "vtt":
        return parse_vtt(content_bytes.decode("utf-8", errors="replace"))
    if ext == "srt":
        return parse_srt(content_bytes.decode("utf-8", errors="replace"))
    if ext == "docx":
        return parse_docx(content_bytes)
    if ext == "pdf":
        return parse_pdf(content_bytes)
    # Default: plain text (.txt or unknown)
    return parse_txt(content_bytes.decode("utf-8", errors="replace"))
