"""Tests for the speaker mapping module."""

from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import MeetingStatus
from app.modules.auth.models import User
from app.modules.meetings.models import Meeting
from app.modules.speakers.models import SpeakerMapping
from app.modules.speakers.service import (
    get_all_speaker_labels,
    get_existing_mappings,
    get_unmapped_speakers,
    submit_mappings,
)
from app.modules.transcripts.models import TranscriptSegment

# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest_asyncio.fixture
async def meeting(db_session: AsyncSession) -> Meeting:
    m = Meeting(
        meeting_id=uuid.uuid4(),
        title="Speaker Test Meeting",
        status=MeetingStatus.NEEDS_SPEAKER_MAPPING.value,
    )
    db_session.add(m)
    await db_session.flush()
    return m


@pytest_asyncio.fixture
async def segments(
    db_session: AsyncSession, meeting: Meeting
) -> list[TranscriptSegment]:
    """Insert 3 speaker labels with 3 segments each."""
    segs = []
    for label in ["Speaker_1", "Speaker_2", "Speaker_3"]:
        for i in range(3):
            seg = TranscriptSegment(
                segment_id=uuid.uuid4(),
                meeting_id=meeting.meeting_id,
                speaker_label=label,
                text=f"This is a meaningful sentence from {label} number {i}.",
                start_time=float(i * 10),
                end_time=float(i * 10 + 8),
            )
            segs.append(seg)
            db_session.add(seg)
    await db_session.flush()
    return segs


# ── get_all_speaker_labels ─────────────────────────────────────────────────────


class TestGetAllSpeakerLabels:
    async def test_returns_distinct_labels(
        self, db_session: AsyncSession, meeting: Meeting, segments: list
    ):
        labels = await get_all_speaker_labels(db_session, meeting.meeting_id)
        assert set(labels) == {"Speaker_1", "Speaker_2", "Speaker_3"}

    async def test_empty_meeting_returns_empty(self, db_session: AsyncSession):
        empty_meeting = Meeting(
            meeting_id=uuid.uuid4(),
            title="Empty",
            status=MeetingStatus.PENDING.value,
        )
        db_session.add(empty_meeting)
        await db_session.flush()
        labels = await get_all_speaker_labels(db_session, empty_meeting.meeting_id)
        assert labels == []


# ── get_unmapped_speakers ──────────────────────────────────────────────────────


class TestGetUnmappedSpeakers:
    async def test_all_unmapped_initially(
        self, db_session: AsyncSession, meeting: Meeting, segments: list
    ):
        unmapped, total = await get_unmapped_speakers(db_session, meeting.meeting_id)
        assert total == 3
        assert len(unmapped) == 3
        labels = {u.speaker_label for u in unmapped}
        assert labels == {"Speaker_1", "Speaker_2", "Speaker_3"}

    async def test_includes_sample_quotes(
        self, db_session: AsyncSession, meeting: Meeting, segments: list
    ):
        unmapped, _ = await get_unmapped_speakers(db_session, meeting.meeting_id)
        for speaker in unmapped:
            assert len(speaker.samples) > 0
            for sample in speaker.samples:
                assert len(sample.text) >= 20

    async def test_mapped_speakers_excluded(
        self, db_session: AsyncSession, meeting: Meeting, segments: list
    ):
        # Map Speaker_1
        mapping = SpeakerMapping(
            meeting_id=meeting.meeting_id,
            speaker_label="Speaker_1",
            mapped_email="alice@example.com",
            mapped_by="manual",
        )
        db_session.add(mapping)
        await db_session.flush()

        unmapped, total = await get_unmapped_speakers(db_session, meeting.meeting_id)
        assert total == 3
        assert len(unmapped) == 2
        assert all(u.speaker_label != "Speaker_1" for u in unmapped)


# ── submit_mappings ────────────────────────────────────────────────────────────


class TestSubmitMappings:
    async def test_partial_mapping_no_re_extract(
        self, db_session: AsyncSession, meeting: Meeting, segments: list
    ):
        with patch(
            "app.modules.speakers.service._trigger_re_extraction"
        ) as mock_trigger:
            saved, remaining, re_triggered = await submit_mappings(
                db_session,
                meeting.meeting_id,
                [("Speaker_1", "alice@example.com")],
            )
            assert len(saved) == 1
            assert remaining == 2
            assert re_triggered is False
            mock_trigger.assert_not_called()

    async def test_full_mapping_triggers_re_extract(
        self, db_session: AsyncSession, meeting: Meeting, segments: list
    ):
        with patch(
            "app.modules.speakers.service._trigger_re_extraction"
        ) as mock_trigger:
            saved, remaining, re_triggered = await submit_mappings(
                db_session,
                meeting.meeting_id,
                [
                    ("Speaker_1", "alice@example.com"),
                    ("Speaker_2", "bob@example.com"),
                    ("Speaker_3", "carol@example.com"),
                ],
            )
            assert remaining == 0
            assert re_triggered is True
            mock_trigger.assert_called_once_with(str(meeting.meeting_id))

    async def test_re_extract_sets_meeting_processing(
        self, db_session: AsyncSession, meeting: Meeting, segments: list
    ):
        with patch("app.modules.speakers.service._trigger_re_extraction"):
            await submit_mappings(
                db_session,
                meeting.meeting_id,
                [
                    ("Speaker_1", "alice@example.com"),
                    ("Speaker_2", "bob@example.com"),
                    ("Speaker_3", "carol@example.com"),
                ],
            )
            await db_session.refresh(meeting)
            assert meeting.status == MeetingStatus.PROCESSING.value

    async def test_upsert_overwrites_existing_mapping(
        self, db_session: AsyncSession, meeting: Meeting, segments: list
    ):
        with patch("app.modules.speakers.service._trigger_re_extraction"):
            await submit_mappings(
                db_session,
                meeting.meeting_id,
                [("Speaker_1", "alice@example.com")],
            )
            # Now overwrite Speaker_1 with a different email
            await submit_mappings(
                db_session,
                meeting.meeting_id,
                [("Speaker_1", "newalice@example.com")],
            )

        existing = await get_existing_mappings(db_session, meeting.meeting_id)
        assert existing["Speaker_1"] == "newalice@example.com"


# ── API endpoints ──────────────────────────────────────────────────────────────


class TestSpeakersApi:
    @pytest_asyncio.fixture
    async def meeting_with_segments(
        self, db_session: AsyncSession, organizer_user: User
    ) -> Meeting:
        m = Meeting(
            meeting_id=uuid.uuid4(),
            title="API Speaker Test",
            status=MeetingStatus.NEEDS_SPEAKER_MAPPING.value,
            organizer_id=organizer_user.user_id,
        )
        db_session.add(m)
        for label in ["Speaker_1", "Speaker_2"]:
            seg = TranscriptSegment(
                segment_id=uuid.uuid4(),
                meeting_id=m.meeting_id,
                speaker_label=label,
                text=f"Hello this is {label} speaking about the project.",
                start_time=0.0,
                end_time=5.0,
            )
            db_session.add(seg)
        await db_session.flush()
        return m

    async def test_get_unmapped_requires_auth(
        self, client, meeting_with_segments: Meeting
    ):
        resp = await client.get(
            f"/meetings/{meeting_with_segments.meeting_id}/speakers/unmapped"
        )
        assert resp.status_code == 401

    async def test_get_unmapped_returns_speakers(
        self, client, meeting_with_segments: Meeting, organizer_headers: dict
    ):
        resp = await client.get(
            f"/meetings/{meeting_with_segments.meeting_id}/speakers/unmapped",
            headers=organizer_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["unmapped_count"] == 2
        assert data["total_speakers"] == 2

    async def test_submit_mappings_endpoint(
        self, client, meeting_with_segments: Meeting, organizer_headers: dict
    ):
        with patch("app.modules.speakers.service._trigger_re_extraction"):
            resp = await client.post(
                f"/meetings/{meeting_with_segments.meeting_id}/speakers/mappings",
                headers=organizer_headers,
                json={
                    "mappings": [
                        {"speaker_label": "Speaker_1", "email": "alice@example.com"},
                        {"speaker_label": "Speaker_2", "email": "bob@example.com"},
                    ]
                },
            )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["saved"]) == 2
        assert data["remaining_unmapped"] == 0
        assert data["re_extraction_triggered"] is True
