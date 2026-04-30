"""Task service: creation from extraction results, approval, token management."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import TaskStatus
from app.config.constants import (CONFIDENCE_THRESHOLD,
                                  NEEDS_CONFIRMATION_THRESHOLD)
from app.config.settings import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.core.security import generate_secure_token
from app.integrations.azure_openai.schemas import (ExtractedTask,
                                                   ExtractionResult)
from app.modules.tasks.models import SecureTaskToken, Task, TaskUpdate

log = get_logger(__name__)


# ── Task creation ──────────────────────────────────────────────────────────────


async def create_tasks_from_extraction(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    result: ExtractionResult,
    created_by: uuid.UUID | None = None,
) -> list[Task]:
    """Persist extracted tasks from GPT-4o output.

    Confidence rules:
      >= CONFIDENCE_THRESHOLD      → status = PENDING_APPROVAL (organizer reviews)
      >= NEEDS_CONFIRMATION_THRESHOLD → status = NEEDS_CONFIRMATION
      < NEEDS_CONFIRMATION_THRESHOLD  → status = NEEDS_CONFIRMATION (assignee unknown)
    """
    tasks: list[Task] = []

    for extracted in result.tasks:
        if not extracted.description.strip():
            continue

        status = _determine_initial_status(extracted)

        task = Task(
            task_id=uuid.uuid4(),
            meeting_id=meeting_id,
            description=extracted.description,
            assignee_email=extracted.assignee_email,
            due_date=_parse_due_date(extracted.due_date),
            confidence=extracted.confidence,
            owner_reason=extracted.owner_reason,
            priority=extracted.priority or "Medium",
            context=extracted.context or None,
            status=status.value,
            created_by=created_by,
        )
        db.add(task)
        tasks.append(task)

    await db.flush()
    log.info("tasks.created", meeting_id=str(meeting_id), count=len(tasks))
    return tasks


async def create_follow_up_tasks_from_extraction(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    result: ExtractionResult,
    created_by: uuid.UUID | None = None,
) -> list[Task]:
    """Persist follow-ups from GPT-4o output as Task records with task_type='follow_up'.

    Follow-up tasks start as PENDING_APPROVAL so the organizer can review them
    before they are dispatched to owners.
    """
    tasks: list[Task] = []

    for fu in result.follow_ups:
        if not fu.item.strip():
            continue

        trigger_type = (
            fu.trigger_type if fu.trigger_type in ("date", "event") else "date"
        )
        # For event-based follow-ups the "due" field is a description, not a parseable date
        due_date = _parse_due_date(fu.due) if trigger_type == "date" else None

        task = Task(
            task_id=uuid.uuid4(),
            meeting_id=meeting_id,
            description=fu.item,
            assignee_email=fu.assignee_email or None,
            due_date=due_date,
            confidence=0.7,
            owner_reason="explicit_mention" if fu.owner else "ambiguous",
            priority="Medium",
            context=f"Owner: {fu.owner}" if fu.owner else None,
            task_type="follow_up",
            trigger_type=trigger_type,
            trigger_condition=fu.trigger_condition or None,
            expected_outcome=fu.expected_outcome or None,
            status=TaskStatus.PENDING_APPROVAL.value,
            created_by=created_by,
        )
        db.add(task)
        tasks.append(task)

    await db.flush()
    log.info("follow_up_tasks.created", meeting_id=str(meeting_id), count=len(tasks))
    return tasks


def _determine_initial_status(extracted: ExtractedTask) -> TaskStatus:
    if extracted.confidence >= CONFIDENCE_THRESHOLD and extracted.assignee_email:
        return TaskStatus.PENDING_APPROVAL
    if extracted.confidence >= NEEDS_CONFIRMATION_THRESHOLD:
        return TaskStatus.NEEDS_CONFIRMATION
    return TaskStatus.NEEDS_CONFIRMATION


def _parse_due_date(raw: str | None):  # type: ignore[return]
    """Parse "YYYY-MM-DD" string into a date object, or None."""
    if not raw:
        return None
    try:
        from datetime import date

        return date.fromisoformat(raw)
    except ValueError:
        return None


# ── Task retrieval ─────────────────────────────────────────────────────────────


async def get_tasks_for_meeting(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Task], int]:
    """Return paginated tasks for a meeting, ordered by confidence desc."""
    from sqlalchemy import func

    count_result = await db.execute(
        select(func.count()).select_from(Task).where(Task.meeting_id == meeting_id)
    )
    total = count_result.scalar_one()

    result = await db.execute(
        select(Task)
        .where(Task.meeting_id == meeting_id)
        .order_by(Task.confidence.desc().nullslast(), Task.created_at.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    tasks = list(result.scalars().all())
    return tasks, total


async def get_task(db: AsyncSession, task_id: uuid.UUID) -> Task:
    result = await db.execute(select(Task).where(Task.task_id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise NotFoundError(f"Task {task_id} not found")
    return task


# ── Task updates ───────────────────────────────────────────────────────────────


async def update_task(
    db: AsyncSession,
    task_id: uuid.UUID,
    *,
    description: str | None = None,
    assignee_email: str | None = None,
    due_date=None,
    status: str | None = None,
    updated_by: str | None = None,
    comment: str | None = None,
) -> Task:
    """Update one or more fields on a task, recording history."""
    task = await get_task(db, task_id)
    old_status = task.status

    if description is not None:
        task.description = description
    if assignee_email is not None:
        task.assignee_email = assignee_email
    if due_date is not None:
        task.due_date = due_date
    if status is not None:
        task.status = status

    if status and status != old_status:
        history = TaskUpdate(
            task_id=task_id,
            old_status=old_status,
            new_status=status,
            comment=comment,
            updated_by=updated_by,
        )
        db.add(history)

    await db.flush()

    # Auto-complete the meeting if all tasks are now in a terminal state
    if status:
        await _auto_complete_meeting_if_done(db, task.meeting_id)

    return task


# ── Approval ───────────────────────────────────────────────────────────────────


async def approve_task(
    db: AsyncSession,
    task_id: uuid.UUID,
    approved_by: str | None = None,
) -> Task:
    """Set task status to APPROVED."""
    return await update_task(
        db,
        task_id,
        status=TaskStatus.APPROVED.value,
        updated_by=approved_by,
        comment="Approved by organizer",
    )


async def approve_all_tasks(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    min_confidence: float = CONFIDENCE_THRESHOLD,
    approved_by: str | None = None,
) -> tuple[int, int]:
    """Bulk-approve all PENDING_APPROVAL tasks >= min_confidence.

    Returns (approved_count, skipped_count).
    """
    result = await db.execute(
        select(Task).where(
            Task.meeting_id == meeting_id,
            Task.status == TaskStatus.PENDING_APPROVAL.value,
        )
    )
    tasks = list(result.scalars().all())

    approved = 0
    skipped = 0
    for task in tasks:
        conf = float(task.confidence or 0)
        if conf >= min_confidence:
            task.status = TaskStatus.APPROVED.value
            history = TaskUpdate(
                task_id=task.task_id,
                old_status=TaskStatus.PENDING_APPROVAL.value,
                new_status=TaskStatus.APPROVED.value,
                updated_by=approved_by,
                comment="Bulk approved",
            )
            db.add(history)
            approved += 1
        else:
            skipped += 1

    await db.flush()
    log.info(
        "tasks.bulk_approved",
        meeting_id=str(meeting_id),
        approved=approved,
        skipped=skipped,
    )
    return approved, skipped


# ── Secure task tokens ─────────────────────────────────────────────────────────


async def generate_task_token(
    db: AsyncSession,
    task_id: uuid.UUID,
) -> SecureTaskToken:
    """Create a new secure token for no-login task updates via email."""
    # expires_at column is TIMESTAMP WITH TIME ZONE — store aware UTC
    expiry = datetime.now(timezone.utc) + timedelta(
        days=settings.TASK_TOKEN_EXPIRY_DAYS
    )
    token_str = generate_secure_token()

    token = SecureTaskToken(
        token=token_str,
        task_id=task_id,
        expires_at=expiry,
    )
    db.add(token)
    await db.flush()
    log.info("token.generated", task_id=str(task_id))
    return token


async def validate_token(
    db: AsyncSession,
    token_str: str,
) -> tuple[SecureTaskToken, Task]:
    """Return (token, task) if the token is valid, or raise ValidationError."""
    result = await db.execute(
        select(SecureTaskToken).where(SecureTaskToken.token == token_str)
    )
    token = result.scalar_one_or_none()

    if not token:
        raise ValidationError("Invalid token")
    if token.is_revoked:
        raise ValidationError("Token has been revoked")
    if token.expires_at < datetime.now(timezone.utc):
        raise ValidationError("Token has expired")

    task = await get_task(db, token.task_id)
    return token, task


async def _auto_complete_meeting_if_done(
    db: AsyncSession, meeting_id: uuid.UUID
) -> None:
    """Set meeting → COMPLETED when every active task is in a terminal state.

    Terminal task statuses: DONE, BLOCKED, CANCELLED.
    Only transitions meetings that are in ACTIVE status.
    """
    from sqlalchemy import func  # noqa: PLC0415

    from app.common.enums import MeetingStatus  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415

    _TERMINAL = {
        TaskStatus.DONE.value,
        TaskStatus.DONE_PENDING_REVIEW.value,
        TaskStatus.BLOCKED.value,
        TaskStatus.CANCELLED.value,
    }

    # Count tasks that are still open (not in a terminal state)
    open_count_result = await db.execute(
        select(func.count())
        .select_from(Task)
        .where(
            Task.meeting_id == meeting_id,
            Task.status.notin_(_TERMINAL),
        )
    )
    open_count: int = open_count_result.scalar_one()

    if open_count > 0:
        return  # still tasks in progress

    # Count total active tasks to avoid completing a meeting with no tasks at all
    total_result = await db.execute(
        select(func.count()).select_from(Task).where(Task.meeting_id == meeting_id)
    )
    if total_result.scalar_one() == 0:
        return

    meeting_result = await db.execute(
        select(Meeting).where(Meeting.meeting_id == meeting_id)
    )
    meeting = meeting_result.scalar_one_or_none()
    if meeting and meeting.status == MeetingStatus.ACTIVE.value:
        meeting.status = MeetingStatus.COMPLETED.value
        log.info("meeting.auto_completed", meeting_id=str(meeting_id))
    await db.flush()


async def apply_token_status_update(
    db: AsyncSession,
    token_str: str,
    new_status: str,
    comment: str | None = None,
    proof_text: str | None = None,
) -> Task:
    """Validate token and update task status (public endpoint path)."""
    token, task = await validate_token(db, token_str)

    old_status = task.status
    task.status = new_status
    meeting_id = task.meeting_id

    # Save proof of completion when follow-up assignee submits it
    if new_status == TaskStatus.DONE_PENDING_REVIEW.value and proof_text:
        task.proof_text = proof_text
        task.proof_submitted_at = datetime.now(timezone.utc)

    history = TaskUpdate(
        task_id=task.task_id,
        old_status=old_status,
        new_status=new_status,
        comment=comment or proof_text,
        updated_by=task.assignee_email or "token_holder",
    )
    db.add(history)

    # Revoke token after use to prevent replay
    token.is_revoked = True

    await db.flush()

    # Auto-complete the meeting when all tasks reach a terminal state
    await _auto_complete_meeting_if_done(db, meeting_id)
    log.info(
        "task.token_update",
        task_id=str(task.task_id),
        old_status=old_status,
        new_status=new_status,
    )
    return task


async def revoke_tokens_for_task(db: AsyncSession, task_id: uuid.UUID) -> None:
    """Revoke all active tokens for a task (e.g., when task is cancelled)."""
    await db.execute(
        update(SecureTaskToken)
        .where(
            SecureTaskToken.task_id == task_id, SecureTaskToken.is_revoked.is_(False)
        )
        .values(is_revoked=True)
    )


# ── Task update history ────────────────────────────────────────────────────────


async def get_task_history(db: AsyncSession, task_id: uuid.UUID) -> list[TaskUpdate]:
    result = await db.execute(
        select(TaskUpdate)
        .where(TaskUpdate.task_id == task_id)
        .order_by(TaskUpdate.updated_at.asc())
    )
    return list(result.scalars().all())
