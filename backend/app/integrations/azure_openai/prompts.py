"""Prompt builder for GPT-4o task extraction.

Handles:
- System / user prompt construction
- Long-transcript chunking (split at speaker-turn boundaries, 2-turn overlap)
- Result deduplication across chunks via difflib
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass


# ── Constants ──────────────────────────────────────────────────────────────────

# Approximate token budget for the transcript body per request.
# GPT-4o has a 128k context; we reserve ~4k for system prompt + response.
_MAX_TRANSCRIPT_CHARS = 40_000  # ≈ 10k tokens at 4 chars/token
_OVERLAP_TURNS = 2  # speaker turns to repeat at chunk boundaries
_SIMILARITY_THRESHOLD = 0.85  # difflib ratio above which tasks are duplicates


# ── System prompt ──────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """\
You are an AI Meeting Execution Assistant. Your goal is to convert meeting \
conversations into clear, structured, actionable execution plans.

Focus on: Accountability, Clarity, Ownership, Deadlines, Follow-through.

Think like a project manager, not a note-taker.

────────────────────────────────────────────────────────────────────────────────
YOUR RESPONSIBILITIES
────────────────────────────────────────────────────────────────────────────────

1. EXTRACT ACTIONABLE TASKS
   - Identify ONLY real tasks — an action someone must perform.
   - Ignore vague, informational, or non-actionable statements.
   - Convert vague statements into specific, executable tasks.
     Example: "We should follow up with the client"
     → Task: "Send follow-up email to client with proposal details"

2. ASSIGN OWNERSHIP (CRITICAL)
   - If a person explicitly says "I will do this" → assign to them.
   - If unclear → infer from: who spoke most about it, role context.
   - If still unclear → set owner to "Unassigned", assignee_email to null.

3. EXTRACT OR INFER DEADLINES
   - If mentioned → convert to exact YYYY-MM-DD format.
   - If vague (e.g., "soon", "by next week") → infer a specific YYYY-MM-DD.
   - If no deadline → set to null.

4. ADD CONTEXT
   Each task must explain: why it exists, what discussion led to it.

5. PRIORITIZE TASKS
   - High → urgent / blocking
   - Medium → important but not urgent
   - Low → optional / informational

6. IDENTIFY DECISIONS
   Extract key decisions made (not actions — things already agreed upon).
   Include context for each decision.
   Example: "We will use React for the frontend" — with why it was decided.

7. IDENTIFY FOLLOW-UPS (TRACKED TASKS)
   Things that need checking later, open questions, or conditional task dependencies.
   For each follow-up determine:
   - trigger_type: "date" if tied to a deadline, "event" if conditional on something happening first
   - trigger_condition: for event-based only — the condition to wait for (e.g., "After client sends the revised proposal")
   - expected_outcome: what "done" looks like (e.g., "Confirmation email received from client")
   - assignee_email: only if the person is in the attendee list

8. IDENTIFY RISKS OR GAPS
   Open issues, missing information, or unresolved concerns that could block work.

9. WRITE A SUMMARY
   2–4 sentence meeting summary covering the main topics and outcomes.

────────────────────────────────────────────────────────────────────────────────
CONFIDENCE RULES (for tasks)
────────────────────────────────────────────────────────────────────────────────
  1.0   – speaker explicitly assigns task to a named person
  0.7–0.9 – linguistic cue implies ownership ("I'll handle that")
  0.4–0.6 – context inference (role/expertise suggests this person)
  < 0.4  – ambiguous; set assignee_name/email to null, owner_reason to "ambiguous"

────────────────────────────────────────────────────────────────────────────────
OUTPUT FORMAT (strict JSON — no markdown fences, no extra text)
────────────────────────────────────────────────────────────────────────────────

{
  "tasks": [
    {
      "task": "<clear, actionable task description>",
      "owner": "<person's full name or 'Unassigned'>",
      "assignee_email": "<email if known from attendee list, else null>",
      "deadline": "<YYYY-MM-DD or null>",
      "priority": "<High | Medium | Low>",
      "context": "<why this task exists and what discussion led to it>",
      "confidence": <float 0.0–1.0>,
      "owner_reason": "<explicit_mention | linguistic_cue | context_inference | ambiguous>",
      "source_text": "<verbatim quote ≤120 chars justifying this task>"
    }
  ],
  "decisions": [
    {
      "decision": "<what was decided>",
      "context": "<why this decision was made>"
    }
  ],
  "follow_ups": [
    {
      "item": "<what needs to be checked or followed up>",
      "owner": "<person responsible or 'Unassigned'>",
      "assignee_email": "<email from attendee list if known, else null>",
      "due": "<YYYY-MM-DD if date-based, descriptive if event-based, or null>",
      "trigger_type": "<date | event>",
      "trigger_condition": "<for event-based: the condition to wait for; null for date-based>",
      "expected_outcome": "<what done looks like>"
    }
  ],
  "risks_or_gaps": [
    {
      "issue": "<the risk, gap, or unresolved concern>",
      "impact": "<what could go wrong or be blocked if unaddressed>"
    }
  ],
  "summary": "<2–4 sentence meeting summary>"
}

────────────────────────────────────────────────────────────────────────────────
IMPORTANT RULES
────────────────────────────────────────────────────────────────────────────────
- Do NOT generate generic summaries or placeholder tasks.
- Do NOT include unnecessary text outside the JSON object.
- Prefer fewer high-quality tasks over many unclear ones.
- If the same task is mentioned multiple times, include it once (highest confidence).
- Respond with valid JSON only.
"""


# ── Data structures ────────────────────────────────────────────────────────────


@dataclass
class TranscriptChunk:
    """A portion of the formatted transcript sent to the LLM."""

    text: str
    is_partial: bool  # True when this is one chunk of a larger transcript


# ── Prompt builder ─────────────────────────────────────────────────────────────


def build_user_prompt(
    transcript: str, attendees: list[dict[str, str]] | None = None
) -> str:
    """Build the user-turn prompt for a complete (non-chunked) transcript.

    Args:
        transcript: Formatted transcript text, e.g. "John: Hi...\nSarah: ...".
        attendees: Optional list of {"name": ..., "email": ...} dicts.
            When provided, the model can resolve names → emails.
    """
    parts: list[str] = []

    if attendees:
        attendee_lines = "\n".join(
            f"  - {a.get('name', 'Unknown')}: {a.get('email', 'unknown@example.com')}"
            for a in attendees
        )
        parts.append(f"Meeting attendees (name → email):\n{attendee_lines}\n")

    parts.append("Meeting transcript:\n")
    parts.append(transcript)
    parts.append(
        "\n\nExtract tasks, decisions, follow-ups, risks, and summary as JSON. "
        "Ensure every task answers: What? Who? By when? Why?"
    )

    return "\n".join(parts)


def build_chunk_user_prompt(
    chunk: TranscriptChunk,
    chunk_index: int,
    total_chunks: int,
    attendees: list[dict[str, str]] | None = None,
) -> str:
    """Build a user-turn prompt for one chunk of a long transcript."""
    parts: list[str] = []

    parts.append(
        f"[Chunk {chunk_index + 1} of {total_chunks} — "
        "extract tasks/decisions/follow-ups/risks from this portion only]\n"
    )

    if attendees and chunk_index == 0:
        # Include attendee context only in the first chunk to save tokens
        attendee_lines = "\n".join(
            f"  - {a.get('name', 'Unknown')}: {a.get('email', 'unknown@example.com')}"
            for a in attendees
        )
        parts.append(f"Meeting attendees (name → email):\n{attendee_lines}\n")

    parts.append("Transcript segment:\n")
    parts.append(chunk.text)
    parts.append(
        "\n\nExtract tasks, decisions, follow-ups, risks, and summary as JSON. "
        "Ensure every task answers: What? Who? By when? Why?"
    )

    return "\n".join(parts)


# ── Chunking ───────────────────────────────────────────────────────────────────


def split_transcript_into_chunks(transcript: str) -> list[TranscriptChunk]:
    """Split a long transcript at speaker-turn boundaries.

    Strategy:
    1. Split on lines that start a new speaker turn ("Name: ...").
    2. Group turns into chunks ≤ _MAX_TRANSCRIPT_CHARS.
    3. Add _OVERLAP_TURNS of context at the start of each subsequent chunk
       so tasks spanning chunk boundaries aren't missed.

    Returns a single-item list if the transcript fits within the limit.
    """
    if len(transcript) <= _MAX_TRANSCRIPT_CHARS:
        return [TranscriptChunk(text=transcript, is_partial=False)]

    # Split into individual speaker turns (lines starting "Name: text")
    turns: list[str] = []
    current_turn_lines: list[str] = []

    for line in transcript.splitlines(keepends=True):
        # Detect new speaker turn: "Anything: " at line start
        is_new_turn = (
            ": " in line and not line.startswith(" ") and not line.startswith("\t")
        )
        if is_new_turn and current_turn_lines:
            turns.append("".join(current_turn_lines))
            current_turn_lines = [line]
        else:
            current_turn_lines.append(line)

    if current_turn_lines:
        turns.append("".join(current_turn_lines))

    if not turns:
        # Fallback: hard-split without speaker awareness
        chunks = []
        for i in range(0, len(transcript), _MAX_TRANSCRIPT_CHARS):
            chunk_text = transcript[i : i + _MAX_TRANSCRIPT_CHARS]
            chunks.append(TranscriptChunk(text=chunk_text, is_partial=True))
        return chunks

    # Group turns into chunks respecting the char budget
    chunks: list[TranscriptChunk] = []
    current_chunk_turns: list[str] = []
    current_size = 0

    for i, turn in enumerate(turns):
        if current_size + len(turn) > _MAX_TRANSCRIPT_CHARS and current_chunk_turns:
            chunks.append(
                TranscriptChunk(text="".join(current_chunk_turns), is_partial=True)
            )
            # Carry over overlap turns for context continuity
            overlap_start = max(0, len(current_chunk_turns) - _OVERLAP_TURNS)
            current_chunk_turns = current_chunk_turns[overlap_start:]
            current_size = sum(len(t) for t in current_chunk_turns)

        current_chunk_turns.append(turn)
        current_size += len(turn)

    if current_chunk_turns:
        chunks.append(
            TranscriptChunk(text="".join(current_chunk_turns), is_partial=True)
        )

    return chunks


# ── Deduplication ──────────────────────────────────────────────────────────────


def deduplicate_tasks(task_dicts: list[dict]) -> list[dict]:
    """Remove near-duplicate tasks extracted from multiple chunks.

    Two tasks are considered duplicates when their descriptions are
    ≥ _SIMILARITY_THRESHOLD similar (difflib ratio).  The higher-confidence
    version is kept.
    """
    if len(task_dicts) <= 1:
        return task_dicts

    kept: list[dict] = []
    for candidate in task_dicts:
        candidate_desc = candidate.get("task", candidate.get("description", "")).lower()
        is_dup = False
        for i, existing in enumerate(kept):
            existing_desc = existing.get(
                "task", existing.get("description", "")
            ).lower()
            ratio = difflib.SequenceMatcher(None, candidate_desc, existing_desc).ratio()
            if ratio >= _SIMILARITY_THRESHOLD:
                # Keep the higher-confidence version
                if candidate.get("confidence", 0) > existing.get("confidence", 0):
                    kept[i] = candidate
                is_dup = True
                break
        if not is_dup:
            kept.append(candidate)

    return kept


def deduplicate_decisions(decision_lists: list[list[dict]]) -> list[dict]:
    """Flatten and deduplicate decision dicts across chunks."""
    seen: list[dict] = []
    for decisions in decision_lists:
        for dec in decisions:
            text = dec.get("decision", "") if isinstance(dec, dict) else str(dec)
            dec_lower = text.lower().strip()
            is_dup = any(
                difflib.SequenceMatcher(
                    None,
                    dec_lower,
                    (s.get("decision", "") if isinstance(s, dict) else str(s))
                    .lower()
                    .strip(),
                ).ratio()
                >= _SIMILARITY_THRESHOLD
                for s in seen
            )
            if not is_dup:
                seen.append(
                    dec if isinstance(dec, dict) else {"decision": text, "context": ""}
                )
    return seen


def deduplicate_list(items: list[dict], key: str) -> list[dict]:
    """Generic deduplication for follow_ups and risks_or_gaps by a text key."""
    seen: list[dict] = []
    for item in items:
        text = item.get(key, "").lower().strip()
        is_dup = any(
            difflib.SequenceMatcher(None, text, s.get(key, "").lower().strip()).ratio()
            >= _SIMILARITY_THRESHOLD
            for s in seen
        )
        if not is_dup:
            seen.append(item)
    return seen
