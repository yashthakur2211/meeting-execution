"""Celery tasks for sending task-assignment and reminder emails.

dispatch_task_emails:
  - Groups APPROVED tasks by assignee_email
  - Generates a secure token per task
  - Builds personalized HTML email (task list + done/blocked links)
  - Sends via EmailClient
  - Sets task status → ACTIVE

send_reminder_emails (called by Celery Beat scheduler):
  - Finds ACTIVE tasks with due dates matching REMINDER_DAYS_BEFORE=[3, 1]
  - Generates fresh tokens and sends reminder emails
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from urllib.parse import urlencode

from app.core.celery_app import celery_app
from app.core.logging import get_logger
from app.jobs._loop import run_async
import app.jobs._model_registry  # noqa: F401 — ensures all FK-referenced tables are in metadata

log = get_logger(__name__)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _run_async(coro):
    return run_async(coro)


def _safe_header(value: str) -> str:
    """Strip CR/LF from user-controlled strings used in email headers."""
    return value.replace("\r", "").replace("\n", "").strip()


def _build_token_url(frontend_url: str, token: str, status: str) -> str:
    """Build a URL that opens the frontend task-confirm page."""
    params = urlencode({"token": token, "status": status})
    return f"{frontend_url}/tasks/update?{params}"


# ── Async core: dispatch ───────────────────────────────────────────────────────

async def _do_dispatch(meeting_id: str) -> dict:
    from sqlalchemy import select  # noqa: PLC0415

    from app.common.enums import TaskStatus  # noqa: PLC0415
    from app.config.settings import settings  # noqa: PLC0415
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.email.client import EmailMessage, email_client  # noqa: PLC0415
    from app.integrations.email.templates import render_task_assignment  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415
    from app.modules.tasks.service import generate_task_token  # noqa: PLC0415

    mid = uuid.UUID(meeting_id)
    sent_count = 0
    skipped_count = 0

    async with AsyncSessionLocal() as db:
        # Load meeting for title + organizer name
        meeting_result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == mid)
        )
        meeting = meeting_result.scalar_one()

        # Load organizer name
        from app.modules.auth.models import User  # noqa: PLC0415
        org_result = await db.execute(
            select(User).where(User.user_id == meeting.organizer_id)
        )
        organizer = org_result.scalar_one_or_none()
        organizer_name = organizer.name if organizer else "Your Meeting Organizer"

        # Load all APPROVED tasks with an assignee email
        tasks_result = await db.execute(
            select(Task).where(
                Task.meeting_id == mid,
                Task.status == TaskStatus.APPROVED.value,
                Task.assignee_email.isnot(None),
            )
        )
        tasks = tasks_result.scalars().all()

        if not tasks:
            log.info("dispatch.no_tasks", meeting_id=meeting_id)
            return {"sent": 0, "skipped": 0}

        # Build email → name lookup from the attendee list (name always beats email-derived)
        from app.modules.attendance.models import Attendance  # noqa: PLC0415
        att_result = await db.execute(
            select(Attendance).where(Attendance.meeting_id == mid)
        )
        attendee_name_map: dict[str, str] = {
            a.email.lower(): a.name
            for a in att_result.scalars().all()
            if a.name
        }

        # Group tasks by assignee email (supports comma-separated multi-assignee)
        grouped: dict[str, list[Task]] = defaultdict(list)
        for task in tasks:
            emails = [e.strip() for e in (task.assignee_email or "").split(",") if e.strip()]
            for email_addr in emails:
                grouped[email_addr].append(task)

        # Send one email per assignee (each containing all their tasks)
        for email_addr, assignee_tasks in grouped.items():
            task_data = []
            for task in assignee_tasks:
                # Generate a fresh secure token per task-assignee pair
                token_obj = await generate_task_token(db, task.task_id)
                token = token_obj.token

                task_data.append({
                    "description": task.description,
                    "due_date": task.due_date.isoformat() if task.due_date else None,
                    "done_url": _build_token_url(settings.FRONTEND_URL, token, "done"),
                    "blocked_url": _build_token_url(settings.FRONTEND_URL, token, "blocked"),
                })

            # Use real attendee name if available; fall back to email-derived display name
            assignee_name = (
                attendee_name_map.get(email_addr.lower())
                or email_addr.split("@")[0].replace(".", " ").title()
            )

            html, plain = render_task_assignment(
                assignee_name=assignee_name,
                meeting_title=meeting.title,
                tasks=task_data,
                organizer_name=organizer_name,
                frontend_url=settings.FRONTEND_URL,
            )

            try:
                await email_client.send(
                    EmailMessage(
                        to=email_addr,
                        subject=_safe_header(f"Action items from: {meeting.title}"),
                        html=html,
                        text=plain,
                        from_name=settings.EMAIL_FROM_NAME,
                        from_email=settings.EMAIL_FROM,
                    )
                )
                # Mark tasks as ACTIVE (email delivered, tracking starts)
                for task in assignee_tasks:
                    task.status = TaskStatus.ACTIVE.value
                sent_count += 1
                log.info(
                    "dispatch.sent",
                    to=email_addr,
                    tasks=len(assignee_tasks),
                    meeting_id=meeting_id,
                )
            except Exception as exc:
                skipped_count += 1
                log.error(
                    "dispatch.send_failed",
                    to=email_addr,
                    error=str(exc),
                    meeting_id=meeting_id,
                )

        # Update meeting status → ACTIVE once emails are sent
        if sent_count > 0:
            from app.common.enums import MeetingStatus  # noqa: PLC0415
            meeting.status = MeetingStatus.ACTIVE.value

        await db.commit()

    return {"sent": sent_count, "skipped": skipped_count}


# ── Async core: reminders ──────────────────────────────────────────────────────

async def _do_send_reminders(days_before: int) -> dict:
    """Find tasks due in `days_before` days and email their assignees."""
    from datetime import date, timedelta  # noqa: PLC0415

    from sqlalchemy import select  # noqa: PLC0415

    from app.common.enums import TaskStatus  # noqa: PLC0415
    from app.config.settings import settings  # noqa: PLC0415
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.email.client import EmailMessage, email_client  # noqa: PLC0415
    from app.integrations.email.templates import render_task_reminder  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415
    from app.modules.tasks.service import generate_task_token  # noqa: PLC0415

    target_date = date.today() + timedelta(days=days_before)
    sent_count = 0

    async with AsyncSessionLocal() as db:
        # Tasks due on target_date that are still ACTIVE
        tasks_result = await db.execute(
            select(Task).where(
                Task.due_date == target_date,
                Task.status == TaskStatus.ACTIVE.value,
                Task.assignee_email.isnot(None),
            )
        )
        tasks = tasks_result.scalars().all()

        if not tasks:
            log.info("reminders.no_tasks", days_before=days_before, target=str(target_date))
            return {"sent": 0}

        # Group by meeting then by assignee
        by_meeting: dict[uuid.UUID, list[Task]] = defaultdict(list)
        for task in tasks:
            by_meeting[task.meeting_id].append(task)

        for meeting_id_val, meeting_tasks in by_meeting.items():
            meeting_result = await db.execute(
                select(Meeting).where(Meeting.meeting_id == meeting_id_val)
            )
            meeting = meeting_result.scalar_one_or_none()
            if not meeting:
                continue

            # Build name lookup for this meeting
            from app.modules.attendance.models import Attendance  # noqa: PLC0415
            att_rows = await db.execute(
                select(Attendance).where(Attendance.meeting_id == meeting_id_val)
            )
            name_map: dict[str, str] = {
                a.email.lower(): a.name
                for a in att_rows.scalars().all()
                if a.name
            }

            grouped: dict[str, list[Task]] = defaultdict(list)
            for task in meeting_tasks:
                grouped[task.assignee_email].append(task)

            for email_addr, assignee_tasks in grouped.items():
                task_data = []
                for task in assignee_tasks:
                    token_obj = await generate_task_token(db, task.task_id)
                    token = token_obj.token
                    task_data.append({
                        "description": task.description,
                        "due_date": task.due_date.isoformat() if task.due_date else None,
                        "done_url": _build_token_url(settings.FRONTEND_URL, token, "done"),
                        "blocked_url": _build_token_url(settings.FRONTEND_URL, token, "blocked"),
                    })

                assignee_name = (
                    name_map.get(email_addr.lower())
                    or email_addr.split("@")[0].replace(".", " ").title()
                )
                html, plain = render_task_reminder(
                    assignee_name=assignee_name,
                    meeting_title=meeting.title,
                    tasks=task_data,
                    days_until_due=days_before,
                    frontend_url=settings.FRONTEND_URL,
                )

                try:
                    await email_client.send(
                        EmailMessage(
                            to=email_addr,
                            subject=_safe_header(f"Reminder: tasks due {'tomorrow' if days_before == 1 else f'in {days_before} days'} — {meeting.title}"),
                            html=html,
                            text=plain,
                            from_name=settings.EMAIL_FROM_NAME,
                            from_email=settings.EMAIL_FROM,
                        )
                    )
                    sent_count += 1
                    log.info("reminder.sent", to=email_addr, days_before=days_before)
                except Exception as exc:
                    log.error("reminder.send_failed", to=email_addr, error=str(exc))

        await db.commit()

    return {"sent": sent_count}


# ── Async core: follow-up check-in reminders ──────────────────────────────────

async def _do_send_followup_reminders() -> dict:
    """Send 'Did you follow up?' emails for overdue ACTIVE follow-up tasks."""
    from sqlalchemy import select  # noqa: PLC0415

    from app.common.enums import TaskStatus  # noqa: PLC0415
    from app.config.settings import settings  # noqa: PLC0415
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.email.client import EmailMessage, email_client  # noqa: PLC0415
    from app.integrations.email.templates import render_followup_checkin  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415
    from app.modules.tasks.service import generate_task_token  # noqa: PLC0415

    sent_count = 0

    async with AsyncSessionLocal() as db:
        # ACTIVE follow-up tasks that have been marked overdue
        tasks_result = await db.execute(
            select(Task).where(
                Task.task_type == "follow_up",
                Task.status == TaskStatus.ACTIVE.value,
                Task.is_overdue.is_(True),
                Task.assignee_email.isnot(None),
            )
        )
        tasks = tasks_result.scalars().all()

        if not tasks:
            log.info("followup_reminders.no_tasks")
            return {"sent": 0}

        # Group by meeting then by assignee
        by_meeting: dict[uuid.UUID, list[Task]] = defaultdict(list)
        for task in tasks:
            by_meeting[task.meeting_id].append(task)

        for meeting_id_val, meeting_tasks in by_meeting.items():
            meeting_result = await db.execute(
                select(Meeting).where(Meeting.meeting_id == meeting_id_val)
            )
            meeting = meeting_result.scalar_one_or_none()
            if not meeting:
                continue

            grouped: dict[str, list[Task]] = defaultdict(list)
            for task in meeting_tasks:
                for email_addr in [e.strip() for e in (task.assignee_email or "").split(",") if e.strip()]:
                    grouped[email_addr].append(task)

            for email_addr, assignee_tasks in grouped.items():
                task_data = []
                for task in assignee_tasks:
                    token_obj = await generate_task_token(db, task.task_id)
                    token = token_obj.token
                    task_data.append({
                        "description": task.description,
                        "trigger_condition": task.trigger_condition,
                        "expected_outcome": task.expected_outcome,
                        "done_url": _build_token_url(settings.FRONTEND_URL, token, "done"),
                        "active_url": _build_token_url(settings.FRONTEND_URL, token, "active"),
                        "blocked_url": _build_token_url(settings.FRONTEND_URL, token, "blocked"),
                    })

                assignee_name = email_addr.split("@")[0].replace(".", " ").title()
                html, plain = render_followup_checkin(
                    assignee_name=assignee_name,
                    meeting_title=meeting.title,
                    tasks=task_data,
                    frontend_url=settings.FRONTEND_URL,
                )

                try:
                    await email_client.send(
                        EmailMessage(
                            to=email_addr,
                            subject=_safe_header(f"Did you follow up? — {meeting.title}"),
                            html=html,
                            text=plain,
                            from_name=settings.EMAIL_FROM_NAME,
                            from_email=settings.EMAIL_FROM,
                        )
                    )
                    sent_count += 1
                    log.info(
                        "followup_reminder.sent",
                        to=email_addr,
                        meeting_id=str(meeting_id_val),
                    )
                except Exception as exc:
                    log.error("followup_reminder.send_failed", to=email_addr, error=str(exc))

        await db.commit()

    return {"sent": sent_count}


# ── Celery tasks ───────────────────────────────────────────────────────────────

@celery_app.task(
    bind=True,
    name="app.jobs.email_tasks.dispatch_task_emails",
    max_retries=3,
    default_retry_delay=60,
    queue="email",
)
def dispatch_task_emails(self, meeting_id: str) -> dict:
    """Send personalised task-assignment emails to all approved-task assignees."""
    try:
        result = _run_async(_do_dispatch(meeting_id))
        log.info("dispatch.complete", meeting_id=meeting_id, **result)
        return result
    except Exception as exc:
        log.error("dispatch.failed", meeting_id=meeting_id, error=str(exc))
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.jobs.email_tasks.send_reminder_emails",
    queue="email",
)
def send_reminder_emails(days_before: int = 1) -> dict:
    """Send reminder emails for tasks due in `days_before` days.

    Called by Celery Beat on a daily schedule (once for each value in
    REMINDER_DAYS_BEFORE).
    """
    try:
        result = _run_async(_do_send_reminders(days_before))
        log.info("reminders.complete", days_before=days_before, **result)
        return result
    except Exception as exc:
        log.error("reminders.failed", days_before=days_before, error=str(exc))
        raise


@celery_app.task(
    name="app.jobs.email_tasks.send_followup_reminders",
    queue="email",
)
def send_followup_reminders() -> dict:
    """Send 'Did you follow up?' check-in emails for overdue follow-up tasks.

    Called by Celery Beat daily — asks owners whether they completed the follow-up
    and provides one-click Done / In Progress / Blocked links.
    """
    try:
        result = _run_async(_do_send_followup_reminders())
        log.info("followup_reminders.complete", **result)
        return result
    except Exception as exc:
        log.error("followup_reminders.failed", error=str(exc))
        raise
