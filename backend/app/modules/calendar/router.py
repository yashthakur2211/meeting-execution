"""Calendar integration API endpoints.

OAuth flows:
  GET /calendar/google/auth      → returns consent-screen URL
  GET /calendar/google/callback  → exchanges code, saves tokens, redirects to frontend
  GET /calendar/microsoft/auth   → returns consent-screen URL
  GET /calendar/microsoft/callback → same

Protected endpoints (require Bearer token):
  GET    /calendar/accounts          → list connected accounts
  DELETE /calendar/accounts/{id}     → disconnect an account
  GET    /calendar/events            → paginated event list
  GET    /calendar/events/{id}       → single event detail
  POST   /calendar/sync              → manual sync trigger
  POST   /calendar/events/{id}/process → promote event → Meeting
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.core.database import get_db
from app.core.logging import get_logger
from app.modules.auth.dependencies import CurrentUser
from app.modules.calendar import service
from app.modules.calendar.schemas import (
    CalendarAuthUrlResponse,
    CalendarEventListResponse,
    CalendarEventResponse,
    ConnectedAccountResponse,
    ProcessEventResponse,
    SyncResultResponse,
)

router = APIRouter(prefix="/calendar", tags=["calendar"])
DbDep = Annotated[AsyncSession, Depends(get_db)]
log = get_logger(__name__)


# ── Connected accounts ────────────────────────────────────────────────────────


@router.get("/accounts", response_model=list[ConnectedAccountResponse])
async def list_accounts(
    current_user: CurrentUser, db: DbDep
) -> list[ConnectedAccountResponse]:
    accounts = await service.get_connected_accounts(db, current_user.user_id)
    return [ConnectedAccountResponse.model_validate(a) for a in accounts]


@router.delete("/accounts/{account_id}")
async def disconnect_account(
    account_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> Response:
    await service.disconnect_account(db, account_id, current_user.user_id)
    await db.commit()
    return Response(status_code=204)


# ── Google OAuth ──────────────────────────────────────────────────────────────


@router.get("/google/auth", response_model=CalendarAuthUrlResponse)
async def google_auth_url(current_user: CurrentUser) -> CalendarAuthUrlResponse:
    """Return the Google consent-screen URL; frontend opens it in a new tab/redirect."""
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(
            status_code=503, detail="Google Calendar integration is not configured."
        )

    from app.integrations.google_calendar.client import (  # noqa: PLC0415
        GoogleCalendarClient,
    )

    state = service.create_oauth_state(current_user.user_id)
    gc = GoogleCalendarClient(
        settings.GOOGLE_CLIENT_ID,
        settings.GOOGLE_CLIENT_SECRET,
        redirect_uri=f"{settings.BACKEND_URL}/api/calendar/google/callback",
    )
    return CalendarAuthUrlResponse(auth_url=gc.get_auth_url(state), provider="google")


@router.get("/google/callback", include_in_schema=False)
async def google_callback(
    code: str,
    state: str,
    db: DbDep,
) -> RedirectResponse:
    """OAuth callback — exchange code, persist tokens, redirect to frontend."""
    from app.integrations.google_calendar.client import (  # noqa: PLC0415
        GoogleCalendarClient,
    )

    try:
        user_id = service.decode_oauth_state(state)
        gc = GoogleCalendarClient(
            settings.GOOGLE_CLIENT_ID,
            settings.GOOGLE_CLIENT_SECRET,
            redirect_uri=f"{settings.BACKEND_URL}/api/calendar/google/callback",
        )
        token_data = await gc.exchange_code(code)
        userinfo = await gc.get_userinfo(token_data["access_token"])

        await service.upsert_connected_account(
            db=db,
            user_id=user_id,
            provider="google",
            provider_user_id=userinfo.get("sub", ""),
            provider_email=userinfo.get("email", ""),
            access_token=token_data["access_token"],
            refresh_token=token_data.get("refresh_token"),
            expires_in=token_data.get("expires_in", 3600),
            scopes=token_data.get("scope", ""),
        )
        await db.commit()

        # Kick off initial background sync (best-effort, don't fail the OAuth flow)
        try:
<<<<<<< HEAD
            import asyncio as _asyncio  # noqa: PLC0415
            from app.modules.calendar.service import sync_all_for_user  # noqa: PLC0415
            from app.core.database import AsyncSessionLocal as _ASL  # noqa: PLC0415

            async def _bg_sync() -> None:
                async with _ASL() as _db:
                    await sync_all_for_user(_db, user_id)
                    await _db.commit()

            _asyncio.ensure_future(_bg_sync())
=======
            from app.jobs.calendar_sync_tasks import (  # noqa: PLC0415
                sync_user_calendars,
            )

            sync_user_calendars.delay(str(user_id))
>>>>>>> 3758ed69e29f17bbe2dc98a45092fa929cff7317
        except Exception:  # noqa: BLE001
            pass

        return RedirectResponse(
            url=f"{settings.FRONTEND_URL}/calendar?connected=google",
            status_code=302,
        )
    except Exception as exc:
        log.error("calendar.google_callback_failed", error=str(exc))
        return RedirectResponse(
            url=f"{settings.FRONTEND_URL}/calendar?error=google_auth_failed",
            status_code=302,
        )


# ── Microsoft OAuth ───────────────────────────────────────────────────────────


@router.get("/microsoft/auth", response_model=CalendarAuthUrlResponse)
async def microsoft_auth_url(current_user: CurrentUser) -> CalendarAuthUrlResponse:
    """Return the Microsoft consent-screen URL."""
    if not settings.MICROSOFT_CLIENT_ID:
        raise HTTPException(
            status_code=503, detail="Microsoft Calendar integration is not configured."
        )

    from app.integrations.microsoft_graph.client import (  # noqa: PLC0415
        MicrosoftGraphClient,
    )

    state = service.create_oauth_state(current_user.user_id)
    mc = MicrosoftGraphClient(
        settings.MICROSOFT_CLIENT_ID,
        settings.MICROSOFT_CLIENT_SECRET,
        redirect_uri=f"{settings.BACKEND_URL}/api/calendar/microsoft/callback",
    )
    return CalendarAuthUrlResponse(
        auth_url=mc.get_auth_url(state), provider="microsoft"
    )


@router.get("/microsoft/callback", include_in_schema=False)
async def microsoft_callback(
    code: str,
    state: str,
    db: DbDep,
) -> RedirectResponse:
    from app.integrations.microsoft_graph.client import (  # noqa: PLC0415
        MicrosoftGraphClient,
    )

    try:
        user_id = service.decode_oauth_state(state)
        mc = MicrosoftGraphClient(
            settings.MICROSOFT_CLIENT_ID,
            settings.MICROSOFT_CLIENT_SECRET,
            redirect_uri=f"{settings.BACKEND_URL}/api/calendar/microsoft/callback",
        )
        token_data = await mc.exchange_code(code)
        profile = await mc.get_profile(token_data["access_token"])

        provider_email = profile.get("mail") or profile.get("userPrincipalName", "")

        await service.upsert_connected_account(
            db=db,
            user_id=user_id,
            provider="microsoft",
            provider_user_id=profile.get("id", ""),
            provider_email=provider_email,
            access_token=token_data["access_token"],
            refresh_token=token_data.get("refresh_token"),
            expires_in=token_data.get("expires_in", 3600),
            scopes=token_data.get("scope", ""),
        )
        await db.commit()

        # Kick off initial background sync (best-effort, don't fail the OAuth flow)
        try:
<<<<<<< HEAD
            import asyncio as _asyncio  # noqa: PLC0415
            from app.modules.calendar.service import sync_all_for_user  # noqa: PLC0415
            from app.core.database import AsyncSessionLocal as _ASL  # noqa: PLC0415

            async def _bg_sync_ms() -> None:
                async with _ASL() as _db:
                    await sync_all_for_user(_db, user_id)
                    await _db.commit()

            _asyncio.ensure_future(_bg_sync_ms())
=======
            from app.jobs.calendar_sync_tasks import (  # noqa: PLC0415
                sync_user_calendars,
            )

            sync_user_calendars.delay(str(user_id))
>>>>>>> 3758ed69e29f17bbe2dc98a45092fa929cff7317
        except Exception:  # noqa: BLE001
            pass

        return RedirectResponse(
            url=f"{settings.FRONTEND_URL}/calendar?connected=microsoft",
            status_code=302,
        )
    except Exception as exc:
        log.error("calendar.microsoft_callback_failed", error=str(exc))
        return RedirectResponse(
            url=f"{settings.FRONTEND_URL}/calendar?error=microsoft_auth_failed",
            status_code=302,
        )


# ── Events ────────────────────────────────────────────────────────────────────


@router.get("/events", response_model=CalendarEventListResponse)
async def list_events(
    current_user: CurrentUser,
    db: DbDep,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    filter: str | None = Query(None, pattern="^(upcoming|past)$"),
) -> CalendarEventListResponse:
    events, total, upcoming, past = await service.list_events(
        db, current_user.user_id, page, page_size, filter
    )
    return CalendarEventListResponse(
        items=[CalendarEventResponse.model_validate(e) for e in events],
        total=total,
        page=page,
        page_size=page_size,
        upcoming_count=upcoming,
        past_count=past,
    )


@router.get("/events/{event_id}", response_model=CalendarEventResponse)
async def get_event(
    event_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> CalendarEventResponse:
    event = await service.get_event_or_404(db, event_id, current_user.user_id)
    return CalendarEventResponse.model_validate(event)


# ── Sync ──────────────────────────────────────────────────────────────────────


@router.post("/sync", response_model=SyncResultResponse)
async def manual_sync(current_user: CurrentUser, db: DbDep) -> SyncResultResponse:
    """Immediately sync all connected calendars for the current user."""
    totals = await service.sync_all_for_user(db, current_user.user_id)
    await db.commit()
    return SyncResultResponse(**totals)


# ── Process event → Meeting ───────────────────────────────────────────────────


@router.post(
    "/events/{event_id}/process",
    response_model=ProcessEventResponse,
    status_code=status.HTTP_201_CREATED,
)
async def process_event(
    event_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbDep,
) -> ProcessEventResponse:
    """Promote a completed calendar event into a platform Meeting record.

    The created Meeting can then receive a recording upload and go through
    the full transcription → extraction pipeline.
    """
    event = await service.get_event_or_404(db, event_id, current_user.user_id)
    meeting_id = await service.promote_event_to_meeting(db, event, current_user.user_id)
    await db.commit()
    return ProcessEventResponse(
        event_id=event_id,
        meeting_id=meeting_id,
        message="Meeting created. Upload a recording to begin AI processing.",
    )
