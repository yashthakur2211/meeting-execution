"""Meeting endpoints — create, upload, list, detail, status polling."""

import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import MeetingStatus
from app.config.constants import (
    MAX_AUDIO_SIZE_BYTES,
    MAX_TRANSCRIPT_SIZE_BYTES,
    SUPPORTED_AUDIO_FORMATS,
    SUPPORTED_TRANSCRIPT_FORMATS,
)
from app.core.database import get_db
from app.integrations.storage.azure_blob import blob_storage
from app.modules.attendance.schemas import AttendanceListResponse, AttendeeCreate
from app.modules.attendance.service import (
    list_attendees,
    parse_csv_file,
    parse_excel_file,
    parse_ics_file,
    upsert_attendees,
)
from app.modules.auth.dependencies import CurrentUser
from app.modules.subscription.dependencies import MeetingQuota
from app.modules.meetings.schemas import (
    CreateMeetingRequest,
    DashboardStatsResponse,
    DispatchOptions,
    MeetingListResponse,
    MeetingResponse,
    MeetingStatusResponse,
    status_to_progress,
)
from app.modules.meetings.service import (
    assert_owner,
    create_meeting,
    get_dashboard_stats,
    get_meeting_or_404,
    list_meetings,
    set_status,
)
from app.modules.recordings.schemas import UploadResponse
from app.modules.recordings.service import create_recording

router = APIRouter(prefix="/meetings", tags=["meetings"])
DbDep = Annotated[AsyncSession, Depends(get_db)]

_limiter = Limiter(key_func=get_remote_address)


@router.post("", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
async def create(
    payload: CreateMeetingRequest,
    current_user: CurrentUser,
    db: DbDep,
    _quota: MeetingQuota,
) -> MeetingResponse:
    """Create a new meeting record (no recording yet)."""
    meeting = await create_meeting(db, payload, current_user.user_id)
    return MeetingResponse.model_validate(meeting)


@router.post(
    "/{meeting_id}/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_recording(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
    audio_file: UploadFile = File(
        ..., description="Meeting recording (.mp3, .mp4, .m4a, .wav, .webm)"
    ),
    attendees_file: UploadFile | None = File(
        None, description="Optional attendees file (.csv, .xlsx, or .ics)"
    ),
) -> UploadResponse:
    """Upload a recording and optionally an attendees file.

    - Validates file format and size.
    - Uploads audio to Azure Blob Storage.
    - Parses attendees file (CSV / Excel / ICS) if provided.
    - Triggers the async AI processing pipeline.
    - Returns 202 immediately — poll ``GET /meetings/{id}/status`` for progress.
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    # ── Validate format ────────────────────────────────────────────────────
    suffix = Path(audio_file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_AUDIO_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported format '{suffix}'. Allowed: {SUPPORTED_AUDIO_FORMATS}",
        )

    # ── Validate size (stream first chunk to check) ────────────────────────
    file_bytes = await audio_file.read()
    if len(file_bytes) > MAX_AUDIO_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {MAX_AUDIO_SIZE_BYTES // (1024*1024)} MB.",
        )

    # ── Check audio-minutes quota ──────────────────────────────────────────
    from app.modules.subscription.service import check_audio_quota, increment_audio_minutes  # noqa: PLC0415
    await check_audio_quota(db, current_user.user_id, len(file_bytes))

    # ── Parse attendees file (CSV / Excel / ICS, optional) ────────────────
    if attendees_file:
        att_bytes = await attendees_file.read()
        att_ext = (attendees_file.filename or "").rsplit(".", 1)[-1].lower()
        if att_ext == "csv":
            attendees: list[AttendeeCreate] = parse_csv_file(att_bytes)
        elif att_ext in ("xlsx", "xls"):
            attendees = parse_excel_file(att_bytes)
        else:
            attendees = parse_ics_file(att_bytes)
        if attendees:
            await upsert_attendees(db, meeting_id, attendees)

    # ── Upload to Azure Blob ───────────────────────────────────────────────
    # Use a server-side content type derived from the validated extension,
    # never the client-supplied Content-Type header.
    _SAFE_MIME: dict[str, str] = {
        ".mp3": "audio/mpeg",
        ".mp4": "video/mp4",
        ".m4a": "audio/mp4",
        ".wav": "audio/wav",
        ".webm": "audio/webm",
    }
    safe_content_type = _SAFE_MIME.get(suffix, "application/octet-stream")
    blob_url = await blob_storage.upload_file(
        file_bytes=file_bytes,
        meeting_id=str(meeting_id),
        original_filename=audio_file.filename or f"recording{suffix}",
        content_type=safe_content_type,
    )

    # ── Persist recording record ───────────────────────────────────────────
    recording = await create_recording(db, meeting_id, blob_url, suffix.lstrip("."))

    # ── Track audio minutes used ───────────────────────────────────────────
    await increment_audio_minutes(db, current_user.user_id, len(file_bytes))

    # ── Mark meeting as processing ─────────────────────────────────────────
    await set_status(db, meeting, MeetingStatus.PROCESSING)

    # ── Enqueue AI pipeline (imported here to avoid circular import) ───────
<<<<<<< HEAD
    from app.workflows.processing_pipeline import start_processing_pipeline, is_local_dev  # noqa: PLC0415
=======
    from app.workflows.processing_pipeline import (  # noqa: PLC0415
        start_processing_pipeline,
    )

>>>>>>> 3758ed69e29f17bbe2dc98a45092fa929cff7317
    try:
        await start_processing_pipeline(str(meeting_id))
    except Exception as _pipeline_exc:
        import logging as _logging  # noqa: PLC0415

        _logging.getLogger(__name__).error(
            "pipeline.trigger_failed meeting_id=%s error=%s", meeting_id, _pipeline_exc
        )
        raise HTTPException(
            status_code=503,
            detail="Pipeline service unavailable. Check Azure Functions deployment.",
        )

    # In local dev the pipeline is skipped; advance to needs_review so the
    # frontend stops polling and the meeting becomes usable.
    if is_local_dev():
        await set_status(db, meeting, MeetingStatus.NEEDS_REVIEW)

    return UploadResponse(
        meeting_id=meeting_id,
        recording_id=recording.recording_id,
    )


@router.post(
    "/{meeting_id}/upload-transcript",
    response_model=UploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_transcript(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
    transcript_file: UploadFile = File(
        ..., description="Transcript file (.txt, .vtt, .srt)"
    ),
    attendees_file: UploadFile | None = File(
        None, description="Optional attendees file (.csv, .xlsx, or .ics)"
    ),
) -> UploadResponse:
    """Upload a pre-made transcript file, skipping Azure Speech transcription.

    - Accepts .txt, .vtt, or .srt transcript files.
    - Parses the file into diarized segments and saves them to the DB.
    - Optionally parses an attendees file (CSV / Excel / ICS) for attendance.
    - Triggers the extraction pipeline (task extraction + summary generation).
    - Returns 202 immediately — poll ``GET /meetings/{id}/status`` for progress.
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    # ── Validate format ────────────────────────────────────────────────────
    suffix = Path(transcript_file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_TRANSCRIPT_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported format '{suffix}'. Allowed: {SUPPORTED_TRANSCRIPT_FORMATS}",
        )

    # ── Read and size-check ────────────────────────────────────────────────
    file_bytes = await transcript_file.read()
    if len(file_bytes) > MAX_TRANSCRIPT_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Transcript file exceeds maximum size of {MAX_TRANSCRIPT_SIZE_BYTES // (1024 * 1024)} MB.",
        )

    # ── Parse attendees file (CSV / Excel / ICS, optional) ────────────────
    if attendees_file:
        att_bytes = await attendees_file.read()
        att_ext = (attendees_file.filename or "").rsplit(".", 1)[-1].lower()
        if att_ext == "csv":
            attendees: list[AttendeeCreate] = parse_csv_file(att_bytes)
        elif att_ext in ("xlsx", "xls"):
            attendees = parse_excel_file(att_bytes)
        else:
            attendees = parse_ics_file(att_bytes)
        if attendees:
            await upsert_attendees(db, meeting_id, attendees)

    # ── Parse transcript file into segments ───────────────────────────────
    from app.utils.transcript_parser import parse_transcript_file  # noqa: PLC0415

    segments = parse_transcript_file(
        transcript_file.filename or f"transcript{suffix}", file_bytes
    )
    if not segments:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Transcript file appears to be empty or could not be parsed.",
        )

    # ── Save segments to DB ────────────────────────────────────────────────
    from app.modules.transcripts.service import save_segments  # noqa: PLC0415

    await save_segments(db, meeting_id, segments)

    # ── Auto speaker mapping (name-based, for transcript uploads) ──────────
    # Unlike audio (where labels are "Guest_0"), transcript parsers produce
    # real names as speaker labels ("John", "Sarah Smith").  Attempt a direct
    # name match against the attendee list so the extraction step receives
    # emails instead of bare names.
    from sqlalchemy import select as _select  # noqa: PLC0415

    from app.modules.attendance.models import Attendance  # noqa: PLC0415
    from app.modules.speakers.models import SpeakerMapping  # noqa: PLC0415

    attendee_rows = await db.execute(
        _select(Attendance).where(Attendance.meeting_id == meeting_id)
    )
    all_attendees = attendee_rows.scalars().all()
    attendee_name_map: dict[str, str] = {
        a.name.lower().strip(): a.email for a in all_attendees if a.name and a.email
    }

    # Collect unique speaker labels from the parsed segments
    unique_labels: set[str] = {seg.speaker_label for seg in segments}
    auto_mapped: set[str] = set()

    for label in unique_labels:
        label_lower = label.lower().strip()
        matched_email: str | None = None

        # 1. Exact match: "John Smith" == attendee name
        if label_lower in attendee_name_map:
            matched_email = attendee_name_map[label_lower]
        else:
            # 2. Partial match: label is a first name or prefix of an attendee name
            for att_name, att_email in attendee_name_map.items():
                if att_name.startswith(label_lower) or label_lower.startswith(
                    att_name.split()[0]
                ):
                    matched_email = att_email
                    break

        if matched_email:
            db.add(
                SpeakerMapping(
                    meeting_id=meeting_id,
                    speaker_label=label,
                    mapped_email=matched_email,
                    mapped_by="auto",
                )
            )
            auto_mapped.add(label)

    await db.flush()

    # ── Decide status: pause for mapping or proceed directly ──────────────
    unresolved = unique_labels - auto_mapped
    needs_mapping = bool(unresolved and all_attendees)

    if needs_mapping:
        # Some speakers couldn't be matched — let the organizer map them.
        # The pipeline will be triggered automatically once all speakers are
        # mapped via POST /meetings/{id}/speakers/mappings.
        await set_status(db, meeting, MeetingStatus.NEEDS_SPEAKER_MAPPING)
    else:
        # All matched (or no attendees) — proceed straight to extraction.
        await set_status(db, meeting, MeetingStatus.PROCESSING)

        # ── Enqueue extraction pipeline ────────────────────────────────────
<<<<<<< HEAD
        from app.workflows.processing_pipeline import start_extraction_pipeline, is_local_dev  # noqa: PLC0415
=======
        from app.workflows.processing_pipeline import (  # noqa: PLC0415
            start_extraction_pipeline,
        )

>>>>>>> 3758ed69e29f17bbe2dc98a45092fa929cff7317
        try:
            await start_extraction_pipeline(str(meeting_id))
        except Exception as _pipeline_exc:
            import logging as _logging  # noqa: PLC0415

            _logging.getLogger(__name__).error(
                "pipeline.trigger_failed meeting_id=%s error=%s",
                meeting_id,
                _pipeline_exc,
            )
            raise HTTPException(
                status_code=503,
                detail="Pipeline service unavailable. Check Azure Functions deployment.",
            )

        # In local dev the pipeline is skipped; advance to needs_review so the
        # frontend stops polling and the meeting becomes usable.
        if is_local_dev():
            await set_status(db, meeting, MeetingStatus.NEEDS_REVIEW)

    # Return a placeholder recording_id (no audio blob was uploaded)
    return UploadResponse(
        meeting_id=meeting_id,
        recording_id=uuid.uuid4(),
    )


@router.post(
    "/{meeting_id}/cancel",
    response_model=MeetingResponse,
    status_code=status.HTTP_200_OK,
)
async def cancel_processing(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> MeetingResponse:
    """Cancel an in-progress meeting pipeline.

    Valid when status is ``pending`` or ``processing``. Sets status to
    ``cancelled`` so the frontend can stop polling and show a cancelled state.
    Any Celery tasks already running will finish their current step then find
    the meeting in a terminal state and stop.
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    if meeting.status not in (
        MeetingStatus.PENDING.value,
        MeetingStatus.PROCESSING.value,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel a meeting in '{meeting.status}' status.",
        )

    # ── Terminate the Durable Functions orchestration ─────────────────────────
    from app.workflows.processing_pipeline import terminate_pipeline  # noqa: PLC0415

    await terminate_pipeline(str(meeting_id))

    await set_status(db, meeting, MeetingStatus.CANCELLED)
    return MeetingResponse.model_validate(meeting)


@router.get(
    "/{meeting_id}/summary",
    status_code=status.HTTP_200_OK,
)
async def get_summary(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> dict:
    """Return the AI-generated summary for a meeting, or null if not yet available."""
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    from sqlalchemy import select  # noqa: PLC0415

    from app.modules.summaries.models import MeetingSummary  # noqa: PLC0415

    result = await db.execute(
        select(MeetingSummary).where(MeetingSummary.meeting_id == meeting_id)
    )
    summary = result.scalar_one_or_none()
    return {
        "content": summary.content if summary else None,
        "generated_by": summary.generated_by if summary else None,
        "created_at": summary.created_at.isoformat() if summary else None,
    }


@router.get(
    "/{meeting_id}/summary/report",
    status_code=status.HTTP_200_OK,
)
@_limiter.limit("5/minute")
async def get_summary_report(
    request: Request,
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> dict:
    """Generate and return a rich HTML meeting report.

    Fetches all meeting data (tasks, attendees, transcript), calls GPT-4.1
    with the Meeting Analyst prompt to generate narrative prose and structured
    next-steps, then fills the HTML report template with both DB data and
    GPT-generated content.

    Returns: {"html": "<complete standalone HTML>"}
    """
    import json as _json  # noqa: PLC0415

    from sqlalchemy import select  # noqa: PLC0415

    from app.integrations.azure_openai.summary_prompts import (  # noqa: PLC0415
        SUMMARY_SYSTEM_PROMPT,
        build_summary_user_prompt,
    )
    from app.modules.attendance.models import Attendance  # noqa: PLC0415
    from app.modules.summaries.report_builder import build_report_html  # noqa: PLC0415
    from app.modules.tasks.models import Task  # noqa: PLC0415
    from app.modules.transcripts.models import TranscriptSegment  # noqa: PLC0415

    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    # ── Load tasks ─────────────────────────────────────────────────────────────
    task_result = await db.execute(
        select(Task).where(Task.meeting_id == meeting_id).order_by(Task.created_at)
    )
    task_rows = task_result.scalars().all()
    tasks = [
        {
            "description": t.description,
            "assignee_email": t.assignee_email,
            "due_date": t.due_date.isoformat() if t.due_date else None,
            "priority": t.priority,
            "status": t.status,
            "confidence": float(t.confidence) if t.confidence is not None else None,
            "is_overdue": t.is_overdue if hasattr(t, "is_overdue") else False,
        }
        for t in task_rows
    ]

    # ── Load attendees ─────────────────────────────────────────────────────────
    att_result = await db.execute(
        select(Attendance).where(Attendance.meeting_id == meeting_id)
    )
    attendee_rows = att_result.scalars().all()
    attendees = [{"name": a.name, "email": a.email} for a in attendee_rows]

    # ── Load transcript (first 200 segments → formatted string) ───────────────
    seg_result = await db.execute(
        select(TranscriptSegment)
        .where(TranscriptSegment.meeting_id == meeting_id)
        .order_by(TranscriptSegment.start_time)
        .limit(200)
    )
    segments = seg_result.scalars().all()
    transcript_lines = []
    for seg in segments:
        speaker = seg.speaker_label or "Speaker"
        st = float(seg.start_time or 0)
        mins = int(st // 60)
        secs = int(st % 60)
        timestamp = f"{mins:02d}:{secs:02d}"
        transcript_lines.append(f"[{timestamp}] {speaker}: {seg.text}")
    formatted_transcript = "\n".join(transcript_lines)

    # ── Call GPT-4.1 for rich summary prose ───────────────────────────────────
    gpt_data: dict = {}
    if formatted_transcript or tasks:
        user_prompt = build_summary_user_prompt(
            transcript=formatted_transcript,
            tasks=tasks,
            attendees=attendees,
            meeting_title=meeting.title,
            meeting_status=meeting.status,
        )
        try:
            from openai import AsyncAzureOpenAI  # noqa: PLC0415

            from app.config.settings import settings as _settings  # noqa: PLC0415

            _client = AsyncAzureOpenAI(
                azure_endpoint=_settings.AZURE_OPENAI_ENDPOINT,
                api_key=_settings.AZURE_OPENAI_KEY,
                api_version=_settings.AZURE_OPENAI_API_VERSION,
            )
            response = await _client.chat.completions.create(
                model=_settings.AZURE_OPENAI_DEPLOYMENT,
                messages=[
                    {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=3000,
            )
            raw = response.choices[0].message.content or "{}"
            gpt_data = _json.loads(raw)
        except Exception as exc:
            # Fall back to minimal data if GPT call fails
            from app.core.logging import get_logger  # noqa: PLC0415

            log = get_logger(__name__)
            log.warning("summary_report.gpt_failed", error=str(exc))
            gpt_data = {
                "meeting_subtitle": f"{meeting.status.replace('_', ' ').title()} meeting",
                "ai_summary_paragraph": (
                    f"This meeting ({meeting.title}) has been processed. "
                    f"{len(tasks)} action item(s) were extracted."
                ),
                "key_outcome_one_line": f"{len(tasks)} tasks assigned to team members.",
                "pipeline_status": {
                    "recording": "Completed",
                    "transcription": "Completed",
                    "speaker_id": "Completed",
                    "extraction": f"Completed · {len(tasks)} tasks",
                    "email": "Not yet dispatched",
                },
                "enriched_decisions": [],
                "next_steps": {"immediate": [], "this_week": [], "follow_ups": []},
                "deliverables": [],
                "transcript_highlights": [],
            }

    # ── Build meeting dict for template ───────────────────────────────────────
    meeting_dict = {
        "title": meeting.title,
        "status": meeting.status,
        "created_at": (
            meeting.created_at.isoformat()
            if hasattr(meeting, "created_at") and meeting.created_at
            else ""
        ),
    }

    html_content = build_report_html(
        meeting=meeting_dict,
        tasks=tasks,
        attendees=attendees,
        gpt_data=gpt_data,
    )

    return {"html": html_content}


@router.get(
    "/{meeting_id}/insights",
    status_code=status.HTTP_200_OK,
)
async def get_insights(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> dict:
    """Return AI-extracted insights for a meeting: decisions, follow-ups, and risks.

    Returns empty lists when the meeting hasn't been processed yet.
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    from sqlalchemy import select  # noqa: PLC0415

    from app.modules.insights.models import MeetingDecision  # noqa: PLC0415
    from app.modules.insights.models import MeetingFollowUp, MeetingRisk

    dec_result = await db.execute(
        select(MeetingDecision)
        .where(MeetingDecision.meeting_id == meeting_id)
        .order_by(MeetingDecision.created_at)
    )
    decisions = dec_result.scalars().all()

    fu_result = await db.execute(
        select(MeetingFollowUp)
        .where(MeetingFollowUp.meeting_id == meeting_id)
        .order_by(MeetingFollowUp.created_at)
    )
    follow_ups = fu_result.scalars().all()

    risk_result = await db.execute(
        select(MeetingRisk)
        .where(MeetingRisk.meeting_id == meeting_id)
        .order_by(MeetingRisk.created_at)
    )
    risks = risk_result.scalars().all()

    return {
        "decisions": [
            {"decision": d.decision, "context": d.context} for d in decisions
        ],
        "follow_ups": [
            {
                "item": f.item,
                "owner": f.owner,
                "due": f.due_date.isoformat() if f.due_date else f.due_label,
            }
            for f in follow_ups
        ],
        "risks_or_gaps": [{"issue": r.issue, "impact": r.impact} for r in risks],
    }


@router.get(
    "/stats", response_model=DashboardStatsResponse, status_code=status.HTTP_200_OK
)
async def get_stats(
    current_user: CurrentUser,
    db: DbDep,
) -> DashboardStatsResponse:
    """Return aggregate task execution metrics across all meetings for the dashboard."""
    data = await get_dashboard_stats(db, current_user.user_id)
    return DashboardStatsResponse(**data)


@router.get("", response_model=MeetingListResponse, status_code=status.HTTP_200_OK)
async def list_my_meetings(
    current_user: CurrentUser,
    db: DbDep,
    page: int = 1,
    page_size: int = 20,
) -> MeetingListResponse:
    """List all meetings created by the authenticated user."""
    meetings, total = await list_meetings(db, current_user.user_id, page, page_size)
    return MeetingListResponse(
        items=[MeetingResponse.model_validate(m) for m in meetings],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{meeting_id}", response_model=MeetingResponse, status_code=status.HTTP_200_OK
)
async def get_meeting(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> MeetingResponse:
    """Return full meeting detail."""
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)
    return MeetingResponse.model_validate(meeting)


@router.get(
    "/{meeting_id}/status",
    response_model=MeetingStatusResponse,
    status_code=status.HTTP_200_OK,
)
async def get_meeting_status(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> MeetingStatusResponse:
    """Lightweight polling endpoint for the frontend processing stepper.

    Poll every 3 seconds until status reaches a terminal state:
    ``needs_review``, ``needs_speaker_mapping``, ``active``, ``completed``, or ``processing_failed``.
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)
    return MeetingStatusResponse(
        meeting_id=meeting.meeting_id,
        status=MeetingStatus(meeting.status),
        progress_percentage=status_to_progress(meeting.status),
    )


@router.get(
    "/{meeting_id}/attendance",
    response_model=AttendanceListResponse,
    status_code=status.HTTP_200_OK,
)
async def get_attendance(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> AttendanceListResponse:
    """Return the attendee list for a meeting."""
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)
    rows = await list_attendees(db, meeting_id)
    return AttendanceListResponse(
        items=[row for row in rows],  # Pydantic validates from_attributes
        total=len(rows),
    )


@router.post(
    "/{meeting_id}/attendance/import",
    response_model=AttendanceListResponse,
    status_code=status.HTTP_200_OK,
)
async def import_attendees(
    meeting_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
    file: UploadFile = File(
        ..., description="CSV (.csv), Excel (.xlsx), or ICS (.ics) file"
    ),
) -> AttendanceListResponse:
    """Import attendees from a CSV, Excel, or ICS file.

    Column detection for CSV/Excel (case-insensitive):
    - Email: 'email', 'email address', 'e-mail'
    - Name:  'name', 'full name', 'display name', 'attendee'
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    content = await file.read()
    filename = (file.filename or "").lower()
    ext = filename.rsplit(".", 1)[-1] if "." in filename else ""

    if ext == "csv":
        attendees = parse_csv_file(content)
    elif ext in ("xlsx", "xls"):
        attendees = parse_excel_file(content)
    elif ext == "ics":
        attendees = parse_ics_file(content)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Upload a .csv, .xlsx, or .ics file.",
        )

    if not attendees:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No valid attendees found in the file. Ensure the file has 'email' and optionally 'name' columns.",
        )

    rows = await upsert_attendees(db, meeting_id, attendees)
    return AttendanceListResponse(items=rows, total=len(rows))


@router.post(
    "/{meeting_id}/attendance",
    response_model=AttendanceListResponse,
    status_code=status.HTTP_200_OK,
)
async def add_attendees(
    meeting_id: uuid.UUID,
    attendees: list[AttendeeCreate],
    current_user: CurrentUser,
    db: DbDep,
) -> AttendanceListResponse:
    """Manually add attendees to a meeting (used when no ICS was uploaded)."""
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)
    rows = await upsert_attendees(db, meeting_id, attendees)
    return AttendanceListResponse(items=rows, total=len(rows))


@router.post(
    "/{meeting_id}/dispatch",
    status_code=status.HTTP_202_ACCEPTED,
)
async def dispatch_emails(
    meeting_id: uuid.UUID,
    options: DispatchOptions,
    current_user: CurrentUser,
    db: DbDep,
) -> dict:
    """Dispatch emails based on selected options.

    Enqueues a Celery job that handles:
    - Personalised task-assignment emails per assignee (send_tasks / send_followups)
    - Meeting summary email to all attendees (send_summary)
    - Full meeting report email to organizer (send_report)

    Returns 202 immediately. Poll ``GET /meetings/{id}/status`` until
    status reaches ``active``.
    """
    meeting = await get_meeting_or_404(db, meeting_id)
    await assert_owner(meeting, current_user.user_id)

    if meeting.status not in (
        MeetingStatus.NEEDS_REVIEW.value,
        MeetingStatus.ACTIVE.value,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot dispatch emails when meeting is in '{meeting.status}' status. "
                "Meeting must be in 'needs_review' or 'active' state."
            ),
        )

    import httpx as _httpx  # noqa: PLC0415

    from app.config.settings import settings as _s  # noqa: PLC0415

    _headers = (
        {"x-functions-key": _s.AZURE_FUNCTIONS_KEY} if _s.AZURE_FUNCTIONS_KEY else {}
    )
    async with _httpx.AsyncClient(timeout=15) as _client:
        _resp = await _client.post(
            f"{_s.AZURE_FUNCTIONS_BASE_URL}/api/dispatch/{meeting_id}",
            json=options.model_dump(),
            headers=_headers,
        )
        if _resp.status_code not in (200, 202):
            _resp.raise_for_status()

    return {"message": "Email dispatch queued", "meeting_id": str(meeting_id)}
