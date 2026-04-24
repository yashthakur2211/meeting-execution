"""Azure Functions app — HTTP triggers + timer triggers for pipeline execution.

Pipeline HTTP triggers (called by FastAPI):
    POST /api/start/full/{meeting_id}       → full pipeline
    POST /api/start/extraction/{meeting_id} → extraction-only pipeline
    POST /api/terminate/{meeting_id}        → cancel (marks DB status)
    POST /api/dispatch/{meeting_id}         → email dispatch

Timer triggers (replace Celery Beat):
    mark_overdue_tasks, auto_proceed_speaker_mapping, auto_complete_meetings,
    send_reminders_*, send_followup_*, escalate_overdue_followups,
    cleanup_expired_tokens

Start locally:
    cd backend && func start
"""

from __future__ import annotations

import asyncio
import json
import logging

import azure.functions as func

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)

log = logging.getLogger(__name__)


async def _run_full_pipeline(meeting_id: str) -> None:
    try:
        from app.jobs.transcription_tasks import _do_transcribe  # noqa: PLC0415
        await _do_transcribe(meeting_id)

        from app.jobs.extraction_tasks import _do_extract  # noqa: PLC0415
        extract_result = await _do_extract(meeting_id)
        summary_text: str = (extract_result or {}).get("summary", "")

        from app.jobs.summary_tasks import _do_generate_summary  # noqa: PLC0415
        await _do_generate_summary(meeting_id, summary_text)

        from app.jobs.extraction_tasks import _do_finalize  # noqa: PLC0415
        await _do_finalize(meeting_id)

        log.info("pipeline.completed meeting_id=%s", meeting_id)
    except Exception as exc:
        log.error("pipeline.failed meeting_id=%s error=%s", meeting_id, exc)
        await _handle_failure(meeting_id, str(exc))


async def _run_extraction_pipeline(meeting_id: str) -> None:
    try:
        from app.jobs.extraction_tasks import _do_extract, _do_finalize  # noqa: PLC0415
        extract_result = await _do_extract(meeting_id)
        summary_text: str = (extract_result or {}).get("summary", "")

        from app.jobs.summary_tasks import _do_generate_summary  # noqa: PLC0415
        await _do_generate_summary(meeting_id, summary_text)

        await _do_finalize(meeting_id)

        log.info("extraction_pipeline.completed meeting_id=%s", meeting_id)
    except Exception as exc:
        log.error("extraction_pipeline.failed meeting_id=%s error=%s", meeting_id, exc)
        await _handle_failure(meeting_id, str(exc))


# ═══════════════════════════════════════════════════════════════════════════════
# PIPELINE HTTP TRIGGERS — called by FastAPI workflows/processing_pipeline.py
# ═══════════════════════════════════════════════════════════════════════════════

@app.route(route="start/full/{meeting_id}", methods=["POST"])
async def http_start_full_pipeline(req: func.HttpRequest) -> func.HttpResponse:
    """Kick off full pipeline in background and return 202 immediately."""
    meeting_id: str = req.route_params["meeting_id"]
    log.info("pipeline.started meeting_id=%s", meeting_id)
    asyncio.ensure_future(_run_full_pipeline(meeting_id))
    return func.HttpResponse(
        json.dumps({"status": "accepted", "meeting_id": meeting_id}),
        mimetype="application/json",
        status_code=202,
    )


@app.route(route="start/extraction/{meeting_id}", methods=["POST"])
async def http_start_extraction_pipeline(req: func.HttpRequest) -> func.HttpResponse:
    """Kick off extraction pipeline in background and return 202 immediately."""
    meeting_id: str = req.route_params["meeting_id"]
    log.info("extraction_pipeline.started meeting_id=%s", meeting_id)
    asyncio.ensure_future(_run_extraction_pipeline(meeting_id))
    return func.HttpResponse(
        json.dumps({"status": "accepted", "meeting_id": meeting_id}),
        mimetype="application/json",
        status_code=202,
    )


@app.route(route="terminate/{meeting_id}", methods=["POST"])
async def http_terminate_pipeline(req: func.HttpRequest) -> func.HttpResponse:
    """Mark meeting as cancelled (pipeline runs synchronously so can't mid-stop)."""
    meeting_id: str = req.route_params["meeting_id"]
    import uuid  # noqa: PLC0415
    from sqlalchemy import select  # noqa: PLC0415
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.common.enums import MeetingStatus  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Meeting).where(Meeting.meeting_id == uuid.UUID(meeting_id))
        )
        meeting = result.scalar_one_or_none()
        if meeting:
            meeting.status = MeetingStatus.CANCELLED.value
            await db.commit()

    log.info("pipeline.terminated meeting_id=%s", meeting_id)
    return func.HttpResponse(
        json.dumps({"terminated": meeting_id}),
        mimetype="application/json",
    )


async def _run_dispatch(meeting_id: str, options: dict) -> None:
    try:
        from app.jobs.email_tasks import _do_dispatch  # noqa: PLC0415
        await _do_dispatch(meeting_id, options)
        log.info("dispatch.completed meeting_id=%s", meeting_id)
    except Exception as exc:
        log.error("dispatch.failed meeting_id=%s error=%s", meeting_id, exc)


@app.route(route="dispatch/{meeting_id}", methods=["POST"])
async def http_dispatch_emails(req: func.HttpRequest) -> func.HttpResponse:
    """Fire email dispatch in background and return 202 immediately."""
    meeting_id: str = req.route_params["meeting_id"]
    try:
        options: dict = req.get_json()
    except ValueError:
        options = {}

    asyncio.ensure_future(_run_dispatch(meeting_id, options))
    return func.HttpResponse(
        json.dumps({"dispatched": meeting_id, "status": "accepted"}),
        mimetype="application/json",
        status_code=202,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# INTERNAL HELPER
# ═══════════════════════════════════════════════════════════════════════════════

async def _handle_failure(meeting_id: str, error: str) -> None:
    """Set meeting status to PROCESSING_FAILED on unrecoverable pipeline error."""
    import uuid  # noqa: PLC0415
    from sqlalchemy import select  # noqa: PLC0415
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.common.enums import MeetingStatus  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415

    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Meeting).where(Meeting.meeting_id == uuid.UUID(meeting_id))
            )
            meeting = result.scalar_one_or_none()
            if meeting and meeting.status != MeetingStatus.CANCELLED.value:
                meeting.status = MeetingStatus.PROCESSING_FAILED.value
                await db.commit()
    except Exception as exc:
        log.error("pipeline.failure_handler_error meeting_id=%s error=%s", meeting_id, exc)


# ═══════════════════════════════════════════════════════════════════════════════
# TIMER TRIGGERS — replace Celery Beat scheduled tasks
# ═══════════════════════════════════════════════════════════════════════════════

@app.timer_trigger(schedule="0 5 0 * * *", arg_name="timer", run_on_startup=False)
async def mark_overdue_tasks(timer: func.TimerRequest) -> None:
    """Daily 00:05 UTC — mark tasks whose due_date has passed as overdue."""
    from app.jobs.scheduled_tasks import _do_mark_overdue  # noqa: PLC0415
    await _do_mark_overdue()


@app.timer_trigger(schedule="0 0 */6 * * *", arg_name="timer", run_on_startup=False)
async def auto_proceed_speaker_mapping(timer: func.TimerRequest) -> None:
    """Every 6 hours — auto-proceed meetings stuck in needs_speaker_mapping."""
    from app.jobs.scheduled_tasks import _do_auto_proceed  # noqa: PLC0415
    await _do_auto_proceed()


@app.timer_trigger(schedule="0 15 0 * * *", arg_name="timer", run_on_startup=False)
async def auto_complete_meetings(timer: func.TimerRequest) -> None:
    """Daily 00:15 UTC — mark meetings as completed when all tasks are done."""
    from app.jobs.scheduled_tasks import _do_auto_complete  # noqa: PLC0415
    await _do_auto_complete()


@app.timer_trigger(schedule="0 0 8 * * *", arg_name="timer", run_on_startup=False)
async def send_reminders_3_days(timer: func.TimerRequest) -> None:
    """Daily 08:00 UTC — reminder emails 3 days before task due date."""
    from app.jobs.email_tasks import _do_send_reminders  # noqa: PLC0415
    await _do_send_reminders(days_before=3)


@app.timer_trigger(schedule="0 5 8 * * *", arg_name="timer", run_on_startup=False)
async def send_reminders_1_day(timer: func.TimerRequest) -> None:
    """Daily 08:05 UTC — reminder emails 1 day before task due date."""
    from app.jobs.email_tasks import _do_send_reminders  # noqa: PLC0415
    await _do_send_reminders(days_before=1)


@app.timer_trigger(schedule="0 0 9 * * *", arg_name="timer", run_on_startup=False)
async def send_followup_reminders(timer: func.TimerRequest) -> None:
    """Daily 09:00 UTC — 'did you follow up?' emails for overdue follow-up tasks."""
    from app.jobs.email_tasks import _do_send_followup_reminders  # noqa: PLC0415
    await _do_send_followup_reminders()


@app.timer_trigger(schedule="0 0 */4 * * *", arg_name="timer", run_on_startup=False)
async def send_followup_halftime_reminders(timer: func.TimerRequest) -> None:
    """Every 4 hours — halftime reminder for follow-up tasks."""
    from app.jobs.email_tasks import _do_send_followup_halftime_reminders  # noqa: PLC0415
    await _do_send_followup_halftime_reminders()


@app.timer_trigger(schedule="0 0 10 * * *", arg_name="timer", run_on_startup=False)
async def escalate_overdue_followups(timer: func.TimerRequest) -> None:
    """Daily 10:00 UTC — escalate overdue follow-up tasks to organizer."""
    from app.jobs.email_tasks import _do_escalate_overdue_followups  # noqa: PLC0415
    await _do_escalate_overdue_followups()


@app.timer_trigger(schedule="0 0 3 * * 1", arg_name="timer", run_on_startup=False)
async def cleanup_expired_tokens(timer: func.TimerRequest) -> None:
    """Weekly Monday 03:00 UTC — purge expired/revoked SecureTaskTokens."""
    from app.jobs.scheduled_tasks import _do_cleanup_tokens  # noqa: PLC0415
    await _do_cleanup_tokens()
