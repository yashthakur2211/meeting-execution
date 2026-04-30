"""Activity functions for sending task-assignment and reminder emails.

_do_dispatch:
  - Groups APPROVED tasks by assignee_email
  - Generates a secure token per task
  - Builds personalized HTML email (task list + done/blocked links)
  - Sends via EmailClient
  - Sets task status → ACTIVE

_do_send_reminders (called by Azure Functions timer triggers):
  - Finds ACTIVE tasks with due dates matching REMINDER_DAYS_BEFORE=[3, 1]
  - Generates fresh tokens and sends reminder emails
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from urllib.parse import urlencode

import app.jobs._model_registry  # noqa: F401 — ensures all FK-referenced tables are in metadata
from app.core.logging import get_logger

log = get_logger(__name__)


# ── Helpers ────────────────────────────────────────────────────────────────────


def _safe_header(value: str) -> str:
    """Strip CR/LF from user-controlled strings used in email headers."""
    return value.replace("\r", "").replace("\n", "").strip()


def _build_token_url(frontend_url: str, token: str, status: str) -> str:
    """Build a URL that opens the frontend task-confirm page."""
    params = urlencode({"token": token, "status": status})
    return f"{frontend_url}/tasks/update?{params}"


# ── Async core: dispatch ───────────────────────────────────────────────────────


async def _do_dispatch(meeting_id: str, options: dict | None = None) -> dict:
    from sqlalchemy import select  # noqa: PLC0415

    from app.common.enums import MeetingStatus, TaskStatus  # noqa: PLC0415
    from app.config.settings import settings  # noqa: PLC0415
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.email.client import EmailMessage  # noqa: PLC0415
    from app.integrations.email.client import email_client
    from app.integrations.email.templates import (  # noqa: PLC0415
        render_meeting_summary,
        render_task_assignment,
    )
    from app.modules.attendance.models import Attendance  # noqa: PLC0415
    from app.modules.auth.models import User  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415
    from app.modules.tasks.service import generate_task_token  # noqa: PLC0415

    opts = options or {}
    send_tasks = opts.get("send_tasks", True)
    send_followups = opts.get("send_followups", False)
    send_summary = opts.get("send_summary", False)
    send_report = opts.get("send_report", False)

    mid = uuid.UUID(meeting_id)
    sent_count = 0
    skipped_count = 0

    # ── Generate summary on-demand if it doesn't exist yet ────────────────────
    # Happens when the pipeline was skipped in local dev or the summary step
    # failed. We create it now so the summary email can still be dispatched.
    if send_summary:
        from sqlalchemy import select as _sel  # noqa: PLC0415
        from app.modules.summaries.models import MeetingSummary as _MS  # noqa: PLC0415
        async with AsyncSessionLocal() as _pre_db:
            _existing = await _pre_db.execute(_sel(_MS).where(_MS.meeting_id == mid))
            if not _existing.scalar_one_or_none():
                log.info("dispatch.generating_summary_on_demand", meeting_id=meeting_id)
                from app.jobs.summary_tasks import _do_generate_summary  # noqa: PLC0415
                await _do_generate_summary(meeting_id)

    async with AsyncSessionLocal() as db:
        meeting_result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == mid)
        )
        meeting = meeting_result.scalar_one()

        org_result = await db.execute(
            select(User).where(User.user_id == meeting.organizer_id)
        )
        organizer = org_result.scalar_one_or_none()
        organizer_name = organizer.name if organizer else "Your Meeting Organizer"
        organizer_email = organizer.email if organizer else None

        att_result = await db.execute(
            select(Attendance).where(Attendance.meeting_id == mid)
        )
        attendees = att_result.scalars().all()
        attendee_name_map: dict[str, str] = {
            a.email.lower(): a.name for a in attendees if a.name
        }

        # ── Task assignment emails ──────────────────────────────────────────────
        if send_tasks or send_followups:
            tasks_result = await db.execute(
                select(Task).where(
                    Task.meeting_id == mid,
                    Task.status == TaskStatus.APPROVED.value,
                    Task.assignee_email.isnot(None),
                )
            )
            all_tasks = tasks_result.scalars().all()

            # Filter by type based on options
            selected_tasks = [
                t
                for t in all_tasks
                if (send_tasks and t.task_type != "follow_up")
                or (send_followups and t.task_type == "follow_up")
            ]

            # Group by assignee
            grouped: dict[str, list[Task]] = defaultdict(list)
            for task in selected_tasks:
                for email_addr in [
                    e.strip()
                    for e in (task.assignee_email or "").split(",")
                    if e.strip()
                ]:
                    grouped[email_addr].append(task)

            for email_addr, assignee_tasks in grouped.items():
                task_data = []
                for task in assignee_tasks:
                    token_obj = await generate_task_token(db, task.task_id)
                    token = token_obj.token
                    done_status = (
                        "done_pending_review"
                        if task.task_type == "follow_up"
                        else "done"
                    )
                    task_data.append(
                        {
                            "description": task.description,
                            "due_date": (
                                task.due_date.isoformat() if task.due_date else None
                            ),
                            "priority": task.priority,
                            "context": task.context,
                            "done_url": _build_token_url(
                                settings.FRONTEND_URL, token, done_status
                            ),
                            "blocked_url": _build_token_url(
                                settings.FRONTEND_URL, token, "blocked"
                            ),
                            "is_follow_up": task.task_type == "follow_up",
                            "trigger_condition": task.trigger_condition,
                            "expected_outcome": task.expected_outcome,
                        }
                    )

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

        # ── Meeting summary email → all attendees ───────────────────────────────
        if send_summary:
            from app.modules.summaries.models import MeetingSummary  # noqa: PLC0415

            summary_result = await db.execute(
                select(MeetingSummary).where(MeetingSummary.meeting_id == mid)
            )
            summary = summary_result.scalar_one_or_none()
            summary_content = summary.content if summary else None

            if summary_content:
                recipients = [a for a in attendees if a.email]
                for att in recipients:
                    att_name = (
                        att.name or att.email.split("@")[0].replace(".", " ").title()
                    )
                    html, plain = render_meeting_summary(
                        attendee_name=att_name,
                        meeting_title=meeting.title,
                        summary_content=summary_content,
                        organizer_name=organizer_name,
                        frontend_url=settings.FRONTEND_URL,
                    )
                    try:
                        await email_client.send(
                            EmailMessage(
                                to=att.email,
                                subject=_safe_header(
                                    f"Meeting summary: {meeting.title}"
                                ),
                                html=html,
                                text=plain,
                                from_name=settings.EMAIL_FROM_NAME,
                                from_email=settings.EMAIL_FROM,
                            )
                        )
                        sent_count += 1
                        log.info(
                            "dispatch.summary_sent", to=att.email, meeting_id=meeting_id
                        )
                    except Exception as exc:
                        skipped_count += 1
                        log.error(
                            "dispatch.summary_failed", to=att.email, error=str(exc)
                        )
            else:
                log.warning("dispatch.no_summary", meeting_id=meeting_id)

        # ── Full meeting report → organizer only (attached as HTML file) ──────────
        if send_report and organizer_email:
            try:
                from app.modules.summaries.models import MeetingSummary  # noqa: PLC0415
                from app.modules.summaries.report_builder import (  # noqa: PLC0415
                    build_report_html,
                )

                summary_result = await db.execute(
                    select(MeetingSummary).where(MeetingSummary.meeting_id == mid)
                )
                summary = summary_result.scalar_one_or_none()
                summary_content = summary.content if summary else ""

                all_tasks_result = await db.execute(
                    select(Task).where(Task.meeting_id == mid)
                )
                all_tasks_for_report = all_tasks_result.scalars().all()

                report_tasks = [
                    {
                        "description": t.description,
                        "assignee_email": t.assignee_email,
                        "due_date": t.due_date.isoformat() if t.due_date else None,
                        "priority": t.priority,
                        "context": t.context,
                        "status": t.status,
                        "confidence": (
                            float(t.confidence) if t.confidence is not None else None
                        ),
                        "is_overdue": bool(t.is_overdue),
                    }
                    for t in all_tasks_for_report
                ]
                report_attendees = [
                    {"name": a.name, "email": a.email} for a in attendees if a.email
                ]
                meeting_dict = {
                    "title": meeting.title,
                    "status": meeting.status,
                    "created_at": str(getattr(meeting, "created_at", "")),
                }

                # Load transcript for GPT
                import json as _json  # noqa: PLC0415

                from app.integrations.azure_openai.summary_prompts import (  # noqa: PLC0415
                    SUMMARY_SYSTEM_PROMPT,
                    build_summary_user_prompt,
                )
                from app.modules.transcripts.models import (  # noqa: PLC0415
                    TranscriptSegment,
                )

                seg_result = await db.execute(
                    select(TranscriptSegment)
                    .where(TranscriptSegment.meeting_id == mid)
                    .order_by(TranscriptSegment.start_time)
                    .limit(200)
                )
                segments = seg_result.scalars().all()
                transcript_lines = []
                for seg in segments:
                    speaker = seg.speaker_label or "Speaker"
                    st = float(seg.start_time or 0)
                    mins, secs = int(st // 60), int(st % 60)
                    transcript_lines.append(
                        f"[{mins:02d}:{secs:02d}] {speaker}: {seg.text}"
                    )
                formatted_transcript = "\n".join(transcript_lines)

                # Call GPT-4.1 to generate full structured report data
                gpt_data: dict = {}
                if formatted_transcript or report_tasks:
                    user_prompt = build_summary_user_prompt(
                        transcript=formatted_transcript,
                        tasks=report_tasks,
                        attendees=report_attendees,
                        meeting_title=meeting.title,
                        meeting_status=meeting.status,
                    )
                    try:
                        from openai import AsyncAzureOpenAI  # noqa: PLC0415

                        from app.config.settings import (  # noqa: PLC0415
                            settings as _cfg,
                        )

                        _oai = AsyncAzureOpenAI(
                            azure_endpoint=_cfg.AZURE_OPENAI_ENDPOINT,
                            api_key=_cfg.AZURE_OPENAI_KEY,
                            api_version=_cfg.AZURE_OPENAI_API_VERSION,
                        )
                        _resp = await _oai.chat.completions.create(
                            model=_cfg.AZURE_OPENAI_DEPLOYMENT,
                            messages=[
                                {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
                                {"role": "user", "content": user_prompt},
                            ],
                            response_format={"type": "json_object"},
                            temperature=0.3,
                            max_tokens=3000,
                        )
                        gpt_data = _json.loads(_resp.choices[0].message.content or "{}")
                    except Exception as _gpt_err:
                        log.warning("dispatch.report_gpt_failed", error=str(_gpt_err))

                # Always ensure required keys are present (GPT fallback)
                gpt_data.setdefault(
                    "meeting_subtitle",
                    f"Full Report — {len(report_tasks)} tasks extracted",
                )
                gpt_data.setdefault(
                    "ai_summary_paragraph",
                    summary_content or "No AI summary available for this meeting.",
                )
                gpt_data.setdefault("key_outcome_one_line", "")
                gpt_data.setdefault("enriched_decisions", [])
                gpt_data.setdefault("transcript_highlights", [])
                gpt_data.setdefault(
                    "next_steps", {"immediate": [], "this_week": [], "follow_ups": []}
                )
                gpt_data.setdefault("deliverables", [])
                gpt_data.setdefault(
                    "pipeline_status",
                    {
                        "recording": "Completed",
                        "transcription": "Completed",
                        "speaker_id": "Completed",
                        "extraction": f"Completed · {len(report_tasks)} tasks",
                        "email": "Dispatched",
                    },
                )

                import io as _io  # noqa: PLC0415

                report_html_str = build_report_html(
                    meeting=meeting_dict,
                    tasks=report_tasks,
                    attendees=report_attendees,
                    gpt_data=gpt_data,
                )

                safe_title = "".join(
                    c if c.isalnum() or c in " -" else "_" for c in meeting.title
                )[:40].strip()

                # Try WeasyPrint for PDF (works on Linux/Docker in production).
                # Falls back to ZIP on Windows dev where GTK libraries are missing.
                try:
                    from weasyprint import HTML as _WeasyprintHTML  # noqa: PLC0415

                    attach_bytes = _WeasyprintHTML(string=report_html_str).write_pdf()
                    attach_filename = f"MeetExec_Report_{safe_title}.pdf"
                    attach_ctype = "application/pdf"
                    attach_icon = "&#128196;"
                    attach_hint = "Open directly to view the full report."
                except Exception as _wp_err:
                    log.warning("dispatch.weasyprint_unavailable", error=str(_wp_err))
                    import zipfile as _zf  # noqa: PLC0415

                    html_name = f"MeetExec_Report_{safe_title}.html"
                    buf = _io.BytesIO()
                    with _zf.ZipFile(buf, "w", _zf.ZIP_DEFLATED) as z:
                        z.writestr(html_name, report_html_str.encode("utf-8"))
                    attach_bytes = buf.getvalue()
                    attach_filename = f"MeetExec_Report_{safe_title}.zip"
                    attach_ctype = "application/zip"
                    attach_icon = "&#128230;"
                    attach_hint = (
                        f"Extract and open <em>{html_name}</em> in any browser."
                    )

                notify_html = (
                    "<html><body style='margin:0;padding:0;background:#f4f4f5;"
                    "font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif'>"
                    "<table width='100%' cellpadding='0' cellspacing='0'><tr><td align='center' style='padding:32px 16px'>"
                    "<table width='600' cellpadding='0' cellspacing='0' style='max-width:600px;background:#fff;"
                    "border-radius:8px;overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,0.08)'>"
                    "<tr><td style='background:#18181b;padding:28px 32px'>"
                    "<p style='margin:0;font-size:20px;color:#fff;font-weight:600'>Full Meeting Report</p>"
                    f"<p style='margin:6px 0 0;font-size:13px;color:#a1a1aa'>{_safe_header(meeting.title)}</p>"
                    "</td></tr>"
                    "<tr><td style='padding:28px 32px'>"
                    f"<p style='margin:0 0 16px;font-size:16px;color:#18181b'>Hi {_safe_header(organizer_name)},</p>"
                    "<p style='margin:0 0 20px;font-size:15px;color:#3f3f46;line-height:1.6'>"
                    "Your full AI-generated meeting report is attached to this email. "
                    f"{attach_hint}"
                    "</p>"
                    "<table cellpadding='0' cellspacing='0' style='background:#f4f4f5;border:1px solid #e4e4e7;"
                    "border-radius:6px;width:100%'><tr><td style='padding:12px 16px;font-size:13px;color:#71717a'>"
                    f"{attach_icon} <strong style='color:#3f3f46'>{attach_filename}</strong>"
                    "</td></tr></table>"
                    f"<p style='margin:20px 0 0'><a href='{settings.FRONTEND_URL}' style='background:#4f46e5;color:#fff;"
                    "padding:10px 20px;border-radius:8px;text-decoration:none;font-weight:600;display:inline-block'>"
                    "Open Dashboard</a></p>"
                    "</td></tr>"
                    "<tr><td style='background:#f4f4f5;padding:20px 32px;border-top:1px solid #e4e4e7;"
                    "font-size:12px;color:#71717a'>"
                    "<p style='margin:0'>Meeting Execution Platform &mdash; Full Report</p>"
                    "</td></tr></table></td></tr></table></body></html>"
                )
                notify_plain = (
                    f"Hi {organizer_name},\n\n"
                    f'Your full meeting report for "{meeting.title}" is attached as {attach_filename}.\n\n'
                    f"Dashboard: {settings.FRONTEND_URL}\n\n\u2014 The MeetExec Team"
                )

                await email_client.send(
                    EmailMessage(
                        to=organizer_email,
                        subject=_safe_header(f"Full meeting report: {meeting.title}"),
                        html=notify_html,
                        text=notify_plain,
                        from_name=settings.EMAIL_FROM_NAME,
                        from_email=settings.EMAIL_FROM,
                        attachments=[
                            {
                                "filename": attach_filename,
                                "content": attach_bytes,
                                "content_type": attach_ctype,
                            }
                        ],
                    )
                )
                sent_count += 1
                log.info(
                    "dispatch.report_sent", to=organizer_email, meeting_id=meeting_id
                )
            except Exception as exc:
                skipped_count += 1
                log.error(
                    "dispatch.report_failed",
                    to=organizer_email,
                    error=str(exc),
                    meeting_id=meeting_id,
                )

        # Mark meeting ACTIVE once task emails sent
        if sent_count > 0 and (send_tasks or send_followups):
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
    from app.integrations.email.client import EmailMessage  # noqa: PLC0415
    from app.integrations.email.client import email_client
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
            log.info(
                "reminders.no_tasks", days_before=days_before, target=str(target_date)
            )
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
                a.email.lower(): a.name for a in att_rows.scalars().all() if a.name
            }

            grouped: dict[str, list[Task]] = defaultdict(list)
            for task in meeting_tasks:
                grouped[task.assignee_email].append(task)

            for email_addr, assignee_tasks in grouped.items():
                task_data = []
                for task in assignee_tasks:
                    token_obj = await generate_task_token(db, task.task_id)
                    token = token_obj.token
                    task_data.append(
                        {
                            "description": task.description,
                            "due_date": (
                                task.due_date.isoformat() if task.due_date else None
                            ),
                            "done_url": _build_token_url(
                                settings.FRONTEND_URL, token, "done"
                            ),
                            "blocked_url": _build_token_url(
                                settings.FRONTEND_URL, token, "blocked"
                            ),
                        }
                    )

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
                            subject=_safe_header(
                                f"Reminder: tasks due {'tomorrow' if days_before == 1 else f'in {days_before} days'} — {meeting.title}"
                            ),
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
    from app.integrations.email.client import EmailMessage  # noqa: PLC0415
    from app.integrations.email.client import email_client
    from app.integrations.email.templates import (  # noqa: PLC0415
        render_followup_checkin,
    )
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
                for email_addr in [
                    e.strip()
                    for e in (task.assignee_email or "").split(",")
                    if e.strip()
                ]:
                    grouped[email_addr].append(task)

            for email_addr, assignee_tasks in grouped.items():
                task_data = []
                for task in assignee_tasks:
                    token_obj = await generate_task_token(db, task.task_id)
                    token = token_obj.token
                    task_data.append(
                        {
                            "description": task.description,
                            "trigger_condition": task.trigger_condition,
                            "expected_outcome": task.expected_outcome,
                            "done_url": _build_token_url(
                                settings.FRONTEND_URL, token, "done"
                            ),
                            "active_url": _build_token_url(
                                settings.FRONTEND_URL, token, "active"
                            ),
                            "blocked_url": _build_token_url(
                                settings.FRONTEND_URL, token, "blocked"
                            ),
                        }
                    )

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
                            subject=_safe_header(
                                f"Did you follow up? — {meeting.title}"
                            ),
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
                    log.error(
                        "followup_reminder.send_failed", to=email_addr, error=str(exc)
                    )

        await db.commit()

    return {"sent": sent_count}


# ── Async core: halftime reminders ────────────────────────────────────────────


async def _do_send_followup_halftime_reminders() -> dict:
    """Send halftime reminder for follow-up tasks where half the deadline has elapsed."""
    from datetime import datetime, timezone  # noqa: PLC0415

    from sqlalchemy import select  # noqa: PLC0415

    from app.common.enums import TaskStatus  # noqa: PLC0415
    from app.config.settings import settings  # noqa: PLC0415
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.email.client import EmailMessage  # noqa: PLC0415
    from app.integrations.email.client import email_client
    from app.integrations.email.templates import (  # noqa: PLC0415
        render_followup_halftime_reminder,
    )
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415
    from app.modules.tasks.service import generate_task_token  # noqa: PLC0415

    now = datetime.now(timezone.utc)
    sent_count = 0

    async with AsyncSessionLocal() as db:
        # ACTIVE follow-up tasks with a due_date that haven't had a halftime reminder sent
        tasks_result = await db.execute(
            select(Task).where(
                Task.task_type == "follow_up",
                Task.status == TaskStatus.ACTIVE.value,
                Task.due_date.isnot(None),
                Task.reminder_sent_at.is_(None),
                Task.assignee_email.isnot(None),
            )
        )
        tasks = tasks_result.scalars().all()

        eligible = []
        for task in tasks:
            if not task.due_date:
                continue
            # created_at may be naive (DB server_default now()) — treat as UTC
            created = task.created_at
            if created.tzinfo is None:
                from datetime import timezone as _tz  # noqa: PLC0415

                created = created.replace(tzinfo=_tz.utc)
            from datetime import datetime as _dt  # noqa: PLC0415

            due_dt = _dt.combine(task.due_date, _dt.min.time()).replace(tzinfo=_tz.utc)
            halfway = created + (due_dt - created) / 2
            if now >= halfway:
                eligible.append(task)

        if not eligible:
            log.info("followup_halftime.no_tasks")
            return {"sent": 0}

        by_meeting: dict[uuid.UUID, list[Task]] = defaultdict(list)
        for task in eligible:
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
                for email_addr in [
                    e.strip()
                    for e in (task.assignee_email or "").split(",")
                    if e.strip()
                ]:
                    grouped[email_addr].append(task)

            for email_addr, assignee_tasks in grouped.items():
                task_data = []
                for task in assignee_tasks:
                    token_obj = await generate_task_token(db, task.task_id)
                    token = token_obj.token
                    done_status = "done_pending_review"
                    task_data.append(
                        {
                            "description": task.description,
                            "due_date": (
                                task.due_date.isoformat() if task.due_date else None
                            ),
                            "trigger_condition": task.trigger_condition,
                            "expected_outcome": task.expected_outcome,
                            "done_url": _build_token_url(
                                settings.FRONTEND_URL, token, done_status
                            ),
                            "blocked_url": _build_token_url(
                                settings.FRONTEND_URL, token, "blocked"
                            ),
                        }
                    )
                    task.reminder_sent_at = now

                assignee_name = email_addr.split("@")[0].replace(".", " ").title()
                html, plain = render_followup_halftime_reminder(
                    assignee_name=assignee_name,
                    meeting_title=meeting.title,
                    tasks=task_data,
                    frontend_url=settings.FRONTEND_URL,
                )

                try:
                    await email_client.send(
                        EmailMessage(
                            to=email_addr,
                            subject=_safe_header(
                                f"Halfway reminder: follow-up due soon — {meeting.title}"
                            ),
                            html=html,
                            text=plain,
                            from_name=settings.EMAIL_FROM_NAME,
                            from_email=settings.EMAIL_FROM,
                        )
                    )
                    sent_count += 1
                    log.info(
                        "followup_halftime.sent",
                        to=email_addr,
                        meeting_id=str(meeting_id_val),
                    )
                except Exception as exc:
                    log.error(
                        "followup_halftime.send_failed", to=email_addr, error=str(exc)
                    )

        await db.commit()

    return {"sent": sent_count}


# ── Async core: escalate overdue follow-ups to organizer ──────────────────────


async def _do_escalate_overdue_followups() -> dict:
    """Email meeting organizer when a follow-up task is overdue and not yet escalated."""
    from datetime import datetime, timezone  # noqa: PLC0415

    from sqlalchemy import select  # noqa: PLC0415

    from app.common.enums import TaskStatus  # noqa: PLC0415
    from app.config.settings import settings  # noqa: PLC0415
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.email.client import EmailMessage  # noqa: PLC0415
    from app.integrations.email.client import email_client
    from app.integrations.email.templates import (  # noqa: PLC0415
        render_followup_escalation,
    )
    from app.modules.auth.models import User  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415

    now = datetime.now(timezone.utc)
    sent_count = 0

    async with AsyncSessionLocal() as db:
        tasks_result = await db.execute(
            select(Task).where(
                Task.task_type == "follow_up",
                Task.status == TaskStatus.ACTIVE.value,
                Task.is_overdue.is_(True),
                Task.escalated_at.is_(None),
                Task.assignee_email.isnot(None),
            )
        )
        tasks = tasks_result.scalars().all()

        if not tasks:
            log.info("followup_escalation.no_tasks")
            return {"sent": 0}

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

            org_result = await db.execute(
                select(User).where(User.user_id == meeting.organizer_id)
            )
            organizer = org_result.scalar_one_or_none()
            if not organizer or not organizer.email:
                continue

            task_data = [
                {
                    "description": t.description,
                    "assignee_email": t.assignee_email,
                    "due_date": t.due_date.isoformat() if t.due_date else None,
                    "trigger_condition": t.trigger_condition,
                    "expected_outcome": t.expected_outcome,
                }
                for t in meeting_tasks
            ]
            html, plain = render_followup_escalation(
                organizer_name=organizer.name or "Meeting Organizer",
                meeting_title=meeting.title,
                tasks=task_data,
                frontend_url=settings.FRONTEND_URL,
            )

            try:
                await email_client.send(
                    EmailMessage(
                        to=organizer.email,
                        subject=_safe_header(
                            f"Escalation: overdue follow-ups — {meeting.title}"
                        ),
                        html=html,
                        text=plain,
                        from_name=settings.EMAIL_FROM_NAME,
                        from_email=settings.EMAIL_FROM,
                    )
                )
                for task in meeting_tasks:
                    task.escalated_at = now
                sent_count += 1
                log.info(
                    "followup_escalation.sent",
                    to=organizer.email,
                    meeting_id=str(meeting_id_val),
                    tasks=len(meeting_tasks),
                )
            except Exception as exc:
                log.error(
                    "followup_escalation.send_failed",
                    to=organizer.email,
                    error=str(exc),
                )

        await db.commit()

    return {"sent": sent_count}


# ── Async core: notify organizer of submitted proof ───────────────────────────


async def _do_notify_proof_submitted(task_id: str) -> dict:
    """Email organizer when an assignee submits proof for a follow-up task."""
    from sqlalchemy import select  # noqa: PLC0415

    from app.config.settings import settings  # noqa: PLC0415
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.integrations.email.client import EmailMessage  # noqa: PLC0415
    from app.integrations.email.client import email_client
    from app.integrations.email.templates import render_proof_submitted  # noqa: PLC0415
    from app.modules.auth.models import User  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415

    tid = uuid.UUID(task_id)

    async with AsyncSessionLocal() as db:
        task_result = await db.execute(select(Task).where(Task.task_id == tid))
        task = task_result.scalar_one_or_none()
        if not task:
            return {"sent": 0}

        meeting_result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == task.meeting_id)
        )
        meeting = meeting_result.scalar_one_or_none()
        if not meeting:
            return {"sent": 0}

        org_result = await db.execute(
            select(User).where(User.user_id == meeting.organizer_id)
        )
        organizer = org_result.scalar_one_or_none()
        if not organizer or not organizer.email:
            return {"sent": 0}

        html, plain = render_proof_submitted(
            organizer_name=organizer.name or "Meeting Organizer",
            meeting_title=meeting.title,
            task_description=task.description,
            assignee_email=task.assignee_email or "unknown",
            proof_text=task.proof_text or "",
            dashboard_url=f"{settings.FRONTEND_URL}/meetings/{task.meeting_id}",
        )

        try:
            await email_client.send(
                EmailMessage(
                    to=organizer.email,
                    subject=_safe_header(
                        f"Proof submitted for review — {meeting.title}"
                    ),
                    html=html,
                    text=plain,
                    from_name=settings.EMAIL_FROM_NAME,
                    from_email=settings.EMAIL_FROM,
                )
            )
            log.info("proof_submitted.sent", to=organizer.email, task_id=task_id)
            return {"sent": 1}
        except Exception as exc:
            log.error("proof_submitted.send_failed", to=organizer.email, error=str(exc))
            return {"sent": 0}
