"""Tasks router — authenticated endpoints + public token-gated endpoints."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.modules.auth.dependencies import CurrentUser
from app.modules.meetings.service import assert_owner, get_meeting_or_404
from app.modules.tasks import service
from app.modules.tasks.schemas import (
    SecureTokenStatusUpdate,
    TaskApproveAllRequest,
    TaskApproveAllResponse,
    TaskListResponse,
    TaskResponse,
    TaskUpdateRequest,
    TaskUpdateResponse,
    TokenValidationResponse,
)

router = APIRouter(tags=["tasks"])
DbDep = Annotated[AsyncSession, Depends(get_db)]
_limiter = Limiter(key_func=get_remote_address)


# ── Meeting-scoped task endpoints ──────────────────────────────────────────────


@router.get(
    "/meetings/{meeting_id}/tasks",
    response_model=TaskListResponse,
)
async def list_tasks(
    meeting_id: uuid.UUID,
    db: DbDep,
    current_user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> TaskListResponse:
    """Return paginated tasks for a meeting."""
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)
    tasks, total = await service.get_tasks_for_meeting(db, meeting_id, page, page_size)
    return TaskListResponse(
        items=[TaskResponse.from_orm_with_label(t) for t in tasks],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/meetings/{meeting_id}/tasks/approve-all",
    response_model=TaskApproveAllResponse,
)
async def approve_all_tasks(
    meeting_id: uuid.UUID,
    body: TaskApproveAllRequest,
    db: DbDep,
    current_user: CurrentUser,
) -> TaskApproveAllResponse:
    """Bulk-approve all PENDING_APPROVAL tasks above a confidence threshold."""
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)
    approved, skipped = await service.approve_all_tasks(
        db,
        meeting_id,
        min_confidence=body.min_confidence,
        approved_by=str(current_user.user_id),
    )
    await db.commit()
    return TaskApproveAllResponse(approved_count=approved, skipped_count=skipped)


# ── Public token-gated endpoints (no auth required) ───────────────────────────
# IMPORTANT: these must be registered BEFORE /tasks/{task_id} so FastAPI does
# not try to coerce the literal path segment "update" into a UUID.


@router.get(
    "/tasks/update",
    response_model=TokenValidationResponse,
    tags=["tasks", "public"],
)
@_limiter.limit("30/minute")
async def validate_task_token(
    request: Request,
    token: str = Query(..., description="Secure task token from email"),
    db: AsyncSession = Depends(get_db),
) -> TokenValidationResponse:
    """Frontend calls this to show task info before the user clicks confirm.

    Returns 410 immediately if the token is expired or revoked — task data
    is never returned for invalid tokens.
    """
    from datetime import datetime, timezone  # noqa: PLC0415

    from sqlalchemy import select  # noqa: PLC0415

    from app.modules.tasks.models import SecureTaskToken  # noqa: PLC0415

    result = await db.execute(
        select(SecureTaskToken).where(SecureTaskToken.token == token)
    )
    db_token = result.scalar_one_or_none()

    if not db_token:
        raise NotFoundError("Token not found")

    # expires_at is TIMESTAMP WITH TIME ZONE — compare with aware UTC
    now = datetime.now(timezone.utc)

    # Reject expired or revoked tokens before returning any task data
    if db_token.is_revoked or db_token.expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This link has expired or already been used.",
        )

    task = await service.get_task(db, db_token.task_id)

    return TokenValidationResponse(
        task_id=task.task_id,
        description=task.description,
        assignee_email=task.assignee_email,
        due_date=task.due_date,
        current_status=task.status,
        is_expired=False,
        is_revoked=False,
        task_type=task.task_type,
        trigger_condition=task.trigger_condition,
        expected_outcome=task.expected_outcome,
    )


@router.patch(
    "/tasks/update",
    response_model=TaskResponse,
    tags=["tasks", "public"],
)
@_limiter.limit("20/minute")
async def apply_task_token_update(
    request: Request,
    token: str = Query(..., description="Secure task token from email"),
    body: SecureTokenStatusUpdate = Body(...),
    db: AsyncSession = Depends(get_db),
) -> TaskResponse:
    """No-login task status update via secure email link.

    Validates the token, applies the status update, and revokes the token
    to prevent replay.
    """
    task = await service.apply_token_status_update(
        db,
        token,
        new_status=body.status,
        comment=body.comment,
        proof_text=body.proof_text,
    )
    await db.commit()

    # Fire-and-forget notification when proof is submitted for review
    if body.status == "done_pending_review":
<<<<<<< HEAD
        import asyncio as _asyncio  # noqa: PLC0415
        from app.jobs.email_tasks import _do_notify_proof_submitted  # noqa: PLC0415
        _asyncio.ensure_future(_do_notify_proof_submitted(str(task.task_id)))
=======
        from app.jobs.email_tasks import notify_proof_submitted  # noqa: PLC0415

        notify_proof_submitted.delay(str(task.task_id))
>>>>>>> 3758ed69e29f17bbe2dc98a45092fa929cff7317

    return TaskResponse.from_orm_with_label(task)


# ── Individual task endpoints ──────────────────────────────────────────────────


async def _assert_task_owner(db: AsyncSession, task_id: uuid.UUID, user_id: uuid.UUID):
    """Verify the calling user owns the meeting this task belongs to."""
    task = await service.get_task(db, task_id)
    meeting = await get_meeting_or_404(db, task.meeting_id)
    await assert_owner(meeting, user_id)
    return task


@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: uuid.UUID,
    db: DbDep,
    current_user: CurrentUser,
) -> TaskResponse:
    task = await _assert_task_owner(db, task_id, current_user.user_id)
    return TaskResponse.from_orm_with_label(task)


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: uuid.UUID,
    body: TaskUpdateRequest,
    db: DbDep,
    current_user: CurrentUser,
) -> TaskResponse:
    """Organizer edits task fields before or after approval."""
    await _assert_task_owner(db, task_id, current_user.user_id)
    task = await service.update_task(
        db,
        task_id,
        description=body.description,
        assignee_email=body.assignee_email or None,
        due_date=body.due_date,
        status=body.status,
        updated_by=str(current_user.user_id),
    )
    await db.commit()
    return TaskResponse.from_orm_with_label(task)


@router.post("/tasks/{task_id}/approve", response_model=TaskResponse)
async def approve_task(
    task_id: uuid.UUID,
    db: DbDep,
    current_user: CurrentUser,
) -> TaskResponse:
    """Approve a single task — moves it to APPROVED status."""
    await _assert_task_owner(db, task_id, current_user.user_id)
    task = await service.approve_task(
        db, task_id, approved_by=str(current_user.user_id)
    )
    await db.commit()
    return TaskResponse.from_orm_with_label(task)


@router.get("/tasks/{task_id}/history", response_model=list[TaskUpdateResponse])
async def get_task_history(
    task_id: uuid.UUID,
    db: DbDep,
    current_user: CurrentUser,
) -> list[TaskUpdateResponse]:
    await _assert_task_owner(db, task_id, current_user.user_id)
    history = await service.get_task_history(db, task_id)
    return [TaskUpdateResponse.model_validate(h) for h in history]
