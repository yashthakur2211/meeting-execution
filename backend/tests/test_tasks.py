"""Tests for tasks module: service layer and API endpoints."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import MeetingStatus, TaskStatus
from app.integrations.azure_openai.schemas import (ExtractedTask,
                                                   ExtractionResult)
from app.modules.meetings.models import Meeting
from app.modules.tasks.models import Task
from app.modules.tasks.service import (apply_token_status_update,
                                       approve_all_tasks, approve_task,
                                       create_tasks_from_extraction,
                                       generate_task_token, validate_token)

# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest_asyncio.fixture
async def meeting(db_session: AsyncSession) -> Meeting:
    m = Meeting(
        meeting_id=uuid.uuid4(),
        title="Test Meeting",
        status=MeetingStatus.NEEDS_REVIEW.value,
    )
    db_session.add(m)
    await db_session.flush()
    return m


def _extraction_result(
    description: str = "Write the proposal",
    email: str | None = "john@example.com",
    confidence: float = 0.8,
    owner_reason: str = "explicit_mention",
) -> ExtractionResult:
    return ExtractionResult(
        tasks=[
            ExtractedTask(
                description=description,
                assignee_email=email,
                assignee_name="John",
                due_date="2026-05-01",
                confidence=confidence,
                owner_reason=owner_reason,
                source_text="John will write the proposal",
            )
        ],
        decisions=["Use Postgres"],
        summary="Short meeting summary.",
    )


# ── create_tasks_from_extraction ───────────────────────────────────────────────


class TestCreateTasksFromExtraction:
    async def test_high_confidence_with_email_is_pending_approval(
        self, db_session: AsyncSession, meeting: Meeting
    ):
        result = _extraction_result(confidence=0.9, email="john@example.com")
        tasks = await create_tasks_from_extraction(
            db_session, meeting.meeting_id, result
        )
        assert len(tasks) == 1
        assert tasks[0].status == TaskStatus.PENDING_APPROVAL.value
        assert tasks[0].assignee_email == "john@example.com"

    async def test_low_confidence_is_needs_confirmation(
        self, db_session: AsyncSession, meeting: Meeting
    ):
        result = _extraction_result(confidence=0.3, email=None)
        tasks = await create_tasks_from_extraction(
            db_session, meeting.meeting_id, result
        )
        assert tasks[0].status == TaskStatus.NEEDS_CONFIRMATION.value

    async def test_medium_confidence_no_email_is_needs_confirmation(
        self, db_session: AsyncSession, meeting: Meeting
    ):
        result = _extraction_result(confidence=0.5, email=None)
        tasks = await create_tasks_from_extraction(
            db_session, meeting.meeting_id, result
        )
        assert tasks[0].status == TaskStatus.NEEDS_CONFIRMATION.value

    async def test_empty_description_skipped(
        self, db_session: AsyncSession, meeting: Meeting
    ):
        result = ExtractionResult(
            tasks=[
                ExtractedTask(
                    description="   ",
                    assignee_email="john@example.com",
                    assignee_name="John",
                    due_date=None,
                    confidence=0.9,
                    owner_reason="explicit_mention",
                    source_text="",
                )
            ]
        )
        tasks = await create_tasks_from_extraction(
            db_session, meeting.meeting_id, result
        )
        assert tasks == []

    async def test_due_date_parsed_correctly(
        self, db_session: AsyncSession, meeting: Meeting
    ):
        result = _extraction_result()
        tasks = await create_tasks_from_extraction(
            db_session, meeting.meeting_id, result
        )
        assert tasks[0].due_date == date(2026, 5, 1)

    async def test_invalid_due_date_becomes_none(
        self, db_session: AsyncSession, meeting: Meeting
    ):
        result = ExtractionResult(
            tasks=[
                ExtractedTask(
                    description="Do something",
                    assignee_email="john@example.com",
                    assignee_name="John",
                    due_date="not-a-date",
                    confidence=0.9,
                    owner_reason="explicit_mention",
                    source_text="source",
                )
            ]
        )
        tasks = await create_tasks_from_extraction(
            db_session, meeting.meeting_id, result
        )
        assert tasks[0].due_date is None


# ── approve_task ───────────────────────────────────────────────────────────────


class TestApproveTask:
    @pytest_asyncio.fixture
    async def pending_task(self, db_session: AsyncSession, meeting: Meeting) -> Task:
        task = Task(
            task_id=uuid.uuid4(),
            meeting_id=meeting.meeting_id,
            description="Review the document",
            assignee_email="alice@example.com",
            status=TaskStatus.PENDING_APPROVAL.value,
            confidence=0.85,
        )
        db_session.add(task)
        await db_session.flush()
        return task

    async def test_approve_sets_approved_status(
        self, db_session: AsyncSession, pending_task: Task
    ):
        task = await approve_task(
            db_session, pending_task.task_id, approved_by="org-uuid"
        )
        assert task.status == TaskStatus.APPROVED.value

    async def test_approve_creates_history_record(
        self, db_session: AsyncSession, pending_task: Task
    ):
        from app.modules.tasks.service import get_task_history  # noqa: PLC0415

        await approve_task(db_session, pending_task.task_id)
        history = await get_task_history(db_session, pending_task.task_id)
        assert len(history) == 1
        assert history[0].new_status == TaskStatus.APPROVED.value
        assert history[0].old_status == TaskStatus.PENDING_APPROVAL.value

    async def test_approve_nonexistent_raises_not_found(self, db_session: AsyncSession):
        from app.core.exceptions import NotFoundError  # noqa: PLC0415

        with pytest.raises(NotFoundError):
            await approve_task(db_session, uuid.uuid4())


# ── approve_all_tasks ──────────────────────────────────────────────────────────


class TestApproveAllTasks:
    @pytest_asyncio.fixture
    async def tasks_set(self, db_session: AsyncSession, meeting: Meeting) -> list[Task]:
        tasks = [
            Task(
                task_id=uuid.uuid4(),
                meeting_id=meeting.meeting_id,
                description=f"Task {i}",
                assignee_email="bob@example.com",
                status=TaskStatus.PENDING_APPROVAL.value,
                confidence=conf,
            )
            for i, conf in enumerate([0.9, 0.7, 0.5, 0.3])
        ]
        for t in tasks:
            db_session.add(t)
        await db_session.flush()
        return tasks

    async def test_approves_tasks_above_threshold(
        self, db_session: AsyncSession, tasks_set: list[Task], meeting: Meeting
    ):
        approved, skipped = await approve_all_tasks(
            db_session, meeting.meeting_id, min_confidence=0.6
        )
        assert approved == 2  # confidence 0.9 and 0.7
        assert skipped == 2  # confidence 0.5 and 0.3

    async def test_approve_all_with_low_threshold(
        self, db_session: AsyncSession, tasks_set: list[Task], meeting: Meeting
    ):
        approved, skipped = await approve_all_tasks(
            db_session, meeting.meeting_id, min_confidence=0.0
        )
        assert approved == 4
        assert skipped == 0

    async def test_no_pending_tasks_returns_zero(
        self, db_session: AsyncSession, meeting: Meeting
    ):
        approved, skipped = await approve_all_tasks(db_session, meeting.meeting_id)
        assert approved == 0
        assert skipped == 0


# ── Secure tokens ──────────────────────────────────────────────────────────────


class TestSecureTokens:
    @pytest_asyncio.fixture
    async def approved_task(self, db_session: AsyncSession, meeting: Meeting) -> Task:
        task = Task(
            task_id=uuid.uuid4(),
            meeting_id=meeting.meeting_id,
            description="Deploy to production",
            assignee_email="dev@example.com",
            status=TaskStatus.APPROVED.value,
            confidence=0.9,
        )
        db_session.add(task)
        await db_session.flush()
        return task

    async def test_generate_token_creates_record(
        self, db_session: AsyncSession, approved_task: Task
    ):
        token = await generate_task_token(db_session, approved_task.task_id)
        assert token.token
        assert len(token.token) >= 32
        assert token.is_revoked is False
        assert token.expires_at > datetime.now(timezone.utc)

    async def test_validate_valid_token(
        self, db_session: AsyncSession, approved_task: Task
    ):
        token_obj = await generate_task_token(db_session, approved_task.task_id)
        validated_token, task = await validate_token(db_session, token_obj.token)
        assert task.task_id == approved_task.task_id
        assert validated_token.is_revoked is False

    async def test_validate_nonexistent_token_raises(self, db_session: AsyncSession):
        from app.core.exceptions import ValidationError  # noqa: PLC0415

        with pytest.raises(ValidationError, match="Invalid token"):
            await validate_token(db_session, "nonexistent-token-string")

    async def test_validate_revoked_token_raises(
        self, db_session: AsyncSession, approved_task: Task
    ):
        from app.core.exceptions import ValidationError  # noqa: PLC0415

        token_obj = await generate_task_token(db_session, approved_task.task_id)
        token_obj.is_revoked = True
        await db_session.flush()
        with pytest.raises(ValidationError, match="revoked"):
            await validate_token(db_session, token_obj.token)

    async def test_validate_expired_token_raises(
        self, db_session: AsyncSession, approved_task: Task
    ):
        from app.core.exceptions import ValidationError  # noqa: PLC0415

        token_obj = await generate_task_token(db_session, approved_task.task_id)
        token_obj.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        await db_session.flush()
        with pytest.raises(ValidationError, match="expired"):
            await validate_token(db_session, token_obj.token)

    async def test_apply_token_update_sets_status_and_revokes(
        self, db_session: AsyncSession, approved_task: Task
    ):
        token_obj = await generate_task_token(db_session, approved_task.task_id)
        task = await apply_token_status_update(
            db_session, token_obj.token, "done", comment="All done!"
        )
        assert task.status == "done"
        # Token should be revoked after use
        await db_session.refresh(token_obj)
        assert token_obj.is_revoked is True


# ── API endpoints ──────────────────────────────────────────────────────────────


class TestTasksApi:
    @pytest_asyncio.fixture
    async def meeting_with_tasks(
        self, db_session: AsyncSession, organizer_headers: dict
    ) -> dict:
        """Create a meeting and two approved tasks via DB, return meeting data."""
        meeting = Meeting(
            meeting_id=uuid.uuid4(),
            title="API Test Meeting",
            status=MeetingStatus.NEEDS_REVIEW.value,
        )
        db_session.add(meeting)
        for i, conf in enumerate([0.9, 0.5]):
            task = Task(
                task_id=uuid.uuid4(),
                meeting_id=meeting.meeting_id,
                description=f"API Task {i}",
                assignee_email=f"user{i}@example.com",
                status=TaskStatus.PENDING_APPROVAL.value,
                confidence=conf,
            )
            db_session.add(task)
        await db_session.flush()
        return {"meeting_id": str(meeting.meeting_id)}

    async def test_list_tasks_requires_auth(
        self, client: AsyncClient, meeting_with_tasks: dict
    ):
        resp = await client.get(f"/meetings/{meeting_with_tasks['meeting_id']}/tasks")
        assert resp.status_code == 401

    async def test_list_tasks_returns_paginated(
        self, client: AsyncClient, meeting_with_tasks: dict, organizer_headers: dict
    ):
        resp = await client.get(
            f"/meetings/{meeting_with_tasks['meeting_id']}/tasks",
            headers=organizer_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert "total" in data
        assert data["total"] == 2

    async def test_approve_all_endpoint(
        self, client: AsyncClient, meeting_with_tasks: dict, organizer_headers: dict
    ):
        resp = await client.post(
            f"/meetings/{meeting_with_tasks['meeting_id']}/tasks/approve-all",
            headers=organizer_headers,
            json={"min_confidence": 0.6},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["approved_count"] == 1  # only 0.9 confidence passes
        assert data["skipped_count"] == 1  # 0.5 skipped

    async def test_token_update_public_endpoint(
        self, client: AsyncClient, db_session: AsyncSession, meeting_with_tasks: dict
    ):
        """PATCH /tasks/update with a valid token updates task status."""
        from sqlalchemy import select  # noqa: PLC0415

        # Get a task from the meeting
        result = await db_session.execute(
            select(Task)
            .where(Task.meeting_id == uuid.UUID(meeting_with_tasks["meeting_id"]))
            .limit(1)
        )
        task = result.scalar_one()

        # Generate a token
        token_obj = await generate_task_token(db_session, task.task_id)
        await db_session.commit()

        resp = await client.patch(
            f"/tasks/update?token={token_obj.token}",
            json={"status": "done", "comment": "Completed!"},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "done"
