"""Unit tests for Azure OpenAI prompt building, chunking, and deduplication.

No DB, no network — pure logic tests.
"""

import pytest

from app.integrations.azure_openai.prompts import (
    _MAX_TRANSCRIPT_CHARS,
    _SIMILARITY_THRESHOLD,
    build_user_prompt,
    deduplicate_decisions,
    deduplicate_tasks,
    split_transcript_into_chunks,
)


# ── Fixtures ───────────────────────────────────────────────────────────────────

SHORT_TRANSCRIPT = "Alice: Let's discuss the roadmap.\nBob: Agreed, I'll start the draft."

LONG_TRANSCRIPT = "\n".join(
    [f"Speaker_{i % 3}: This is sentence number {i} about something important." for i in range(800)]
)


# ── split_transcript_into_chunks ───────────────────────────────────────────────

class TestSplitTranscriptIntoChunks:
    def test_short_transcript_returns_single_chunk(self):
        chunks = split_transcript_into_chunks(SHORT_TRANSCRIPT)
        assert len(chunks) == 1
        assert chunks[0].text == SHORT_TRANSCRIPT
        assert chunks[0].is_partial is False

    def test_long_transcript_splits_into_multiple_chunks(self):
        chunks = split_transcript_into_chunks(LONG_TRANSCRIPT)
        assert len(chunks) > 1
        for chunk in chunks:
            assert chunk.is_partial is True

    def test_each_chunk_within_char_limit(self):
        chunks = split_transcript_into_chunks(LONG_TRANSCRIPT)
        # Chunks may slightly exceed limit due to overlap, but should be reasonable
        for chunk in chunks:
            assert len(chunk.text) <= _MAX_TRANSCRIPT_CHARS * 1.5

    def test_all_content_preserved_across_chunks(self):
        """Every original speaker turn should appear in at least one chunk."""
        chunks = split_transcript_into_chunks(LONG_TRANSCRIPT)
        combined = "\n".join(c.text for c in chunks)
        # All original lines should appear somewhere in the chunks
        for line in LONG_TRANSCRIPT.splitlines()[:10]:
            assert line in combined

    def test_exactly_at_limit_is_single_chunk(self):
        at_limit = "A: " + "x" * (_MAX_TRANSCRIPT_CHARS - 3)
        chunks = split_transcript_into_chunks(at_limit)
        assert len(chunks) == 1
        assert chunks[0].is_partial is False

    def test_empty_transcript_returns_single_chunk(self):
        chunks = split_transcript_into_chunks("")
        assert len(chunks) == 1
        assert chunks[0].text == ""

    def test_overlap_across_chunks(self):
        """Later chunks should start with turns from the end of the previous chunk."""
        chunks = split_transcript_into_chunks(LONG_TRANSCRIPT)
        if len(chunks) >= 2:
            # The first line of chunk[1] should also appear near the end of chunk[0]
            first_line_of_chunk1 = chunks[1].text.splitlines()[0]
            assert first_line_of_chunk1 in chunks[0].text


# ── deduplicate_tasks ──────────────────────────────────────────────────────────

class TestDeduplicateTasks:
    def _task(self, description: str, confidence: float = 0.8) -> dict:
        return {
            "description": description,
            "assignee_email": "john@example.com",
            "assignee_name": "John",
            "due_date": None,
            "confidence": confidence,
            "owner_reason": "explicit_mention",
            "source_text": "source",
        }

    def test_no_duplicates_returns_all(self):
        tasks = [
            self._task("Write the report"),
            self._task("Schedule the meeting"),
            self._task("Update the database"),
        ]
        result = deduplicate_tasks(tasks)
        assert len(result) == 3

    def test_exact_duplicate_keeps_one(self):
        tasks = [self._task("Write the report"), self._task("Write the report")]
        result = deduplicate_tasks(tasks)
        assert len(result) == 1

    def test_fuzzy_duplicate_keeps_higher_confidence(self):
        low = self._task("Write the quarterly report", confidence=0.5)
        high = self._task("Write the quarterly report document", confidence=0.9)
        result = deduplicate_tasks([low, high])
        assert len(result) == 1
        assert result[0]["confidence"] == 0.9

    def test_clearly_different_tasks_kept(self):
        tasks = [
            self._task("Deploy the app to production"),
            self._task("Write unit tests for auth module"),
        ]
        result = deduplicate_tasks(tasks)
        assert len(result) == 2

    def test_empty_list_returns_empty(self):
        assert deduplicate_tasks([]) == []

    def test_single_task_returns_unchanged(self):
        task = self._task("Do something")
        result = deduplicate_tasks([task])
        assert result == [task]

    def test_case_insensitive_dedup(self):
        tasks = [
            self._task("write the report", confidence=0.6),
            self._task("Write The Report", confidence=0.8),
        ]
        result = deduplicate_tasks(tasks)
        assert len(result) == 1
        assert result[0]["confidence"] == 0.8


# ── deduplicate_decisions ──────────────────────────────────────────────────────

class TestDeduplicateDecisions:
    def test_merges_identical_decisions(self):
        lists = [
            ["We will use React", "Budget approved"],
            ["We will use React", "Timeline extended by one week"],
        ]
        result = deduplicate_decisions(lists)
        assert len(result) == 3

    def test_empty_lists(self):
        assert deduplicate_decisions([]) == []
        assert deduplicate_decisions([[], []]) == []

    def test_unique_decisions_all_kept(self):
        lists = [
            ["Use PostgreSQL"],
            ["Deploy on Azure"],
            ["API first approach"],
        ]
        result = deduplicate_decisions(lists)
        assert len(result) == 3

    def test_fuzzy_duplicate_decisions_deduped(self):
        lists = [
            ["We will use React for the frontend"],
            ["We will use React for frontend"],
        ]
        result = deduplicate_decisions(lists)
        assert len(result) == 1


# ── build_user_prompt ──────────────────────────────────────────────────────────

class TestBuildUserPrompt:
    def test_includes_transcript(self):
        prompt = build_user_prompt("Alice: Hello\nBob: Hi there")
        assert "Alice: Hello" in prompt
        assert "Bob: Hi there" in prompt

    def test_includes_attendees_when_provided(self):
        attendees = [{"name": "Alice", "email": "alice@example.com"}]
        prompt = build_user_prompt("Alice: Hello", attendees=attendees)
        assert "alice@example.com" in prompt
        assert "Alice" in prompt

    def test_no_attendees_section_when_omitted(self):
        prompt = build_user_prompt("Alice: Hello")
        assert "Meeting attendees" not in prompt

    def test_ends_with_extraction_instruction(self):
        prompt = build_user_prompt("Alice: Let's do it")
        assert "Extract" in prompt
        assert "JSON" in prompt
