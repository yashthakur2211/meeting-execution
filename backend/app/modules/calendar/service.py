"""Calendar integration business logic.

Responsibilities:
  - OAuth state generation / validation (signed JWT, no Redis round-trip)
  - Upsert / disconnect connected accounts
  - Token refresh with automatic DB update
  - Sync Google / Microsoft events → calendar_events + calendar_participants
  - Detect and mark completed events
  - Promote a calendar event into a platform Meeting for AI processing
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import structlog
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.core.encryption import decrypt_token, encrypt_token
from app.core.exceptions import (ForbiddenError, NotFoundError,
                                 UnauthorizedError)
from app.modules.calendar.models import (CalendarEvent, CalendarParticipant,
                                         ConnectedAccount)

log = structlog.get_logger(__name__)

# ── OAuth state (signed 10-min JWT, type="oauth_state") ───────────────────────


def create_oauth_state(user_id: uuid.UUID) -> str:
    """Encode user_id + nonce into a short-lived signed JWT for CSRF protection."""
    import jwt  # PyJWT  # noqa: PLC0415

    payload = {
        "sub": str(user_id),
        "nonce": secrets.token_hex(16),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
        "type": "oauth_state",
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def decode_oauth_state(state: str) -> uuid.UUID:
    """Validate state token; return the encoded user_id or raise UnauthorizedError."""
    import jwt  # noqa: PLC0415

    try:
        payload = jwt.decode(state, settings.SECRET_KEY, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError(
            "OAuth state has expired. Please try connecting again."
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid OAuth state parameter.") from exc

    if payload.get("type") != "oauth_state":
        raise UnauthorizedError("Invalid OAuth state type.")

    return uuid.UUID(payload["sub"])


# ── Token refresh ─────────────────────────────────────────────────────────────


async def _refresh_google(db: AsyncSession, account: ConnectedAccount) -> str:
    from app.integrations.google_calendar.client import \
        GoogleCalendarClient  # noqa: PLC0415

    client = GoogleCalendarClient(
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        redirect_uri=f"{settings.BACKEND_URL}/api/calendar/google/callback",
    )
    data = await client.refresh_access_token(decrypt_token(account.refresh_token))  # type: ignore[arg-type]
    _apply_token_update(account, data)
    await db.flush()
    return data["access_token"]


async def _refresh_microsoft(db: AsyncSession, account: ConnectedAccount) -> str:
    from app.integrations.microsoft_graph.client import \
        MicrosoftGraphClient  # noqa: PLC0415

    client = MicrosoftGraphClient(
        client_id=settings.MICROSOFT_CLIENT_ID,
        client_secret=settings.MICROSOFT_CLIENT_SECRET,
        redirect_uri=f"{settings.BACKEND_URL}/api/calendar/microsoft/callback",
    )
    data = await client.refresh_access_token(decrypt_token(account.refresh_token))  # type: ignore[arg-type]
    _apply_token_update(account, data)
    await db.flush()
    return data["access_token"]


def _apply_token_update(account: ConnectedAccount, token_data: dict[str, Any]) -> None:
    """Write new token values back to the ORM object (no flush)."""
    account.access_token = encrypt_token(token_data["access_token"])
    if "refresh_token" in token_data:
        account.refresh_token = encrypt_token(token_data["refresh_token"])
    expires_in = token_data.get("expires_in", 3600)
    account.token_expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=expires_in
    )
    account.updated_at = datetime.now(timezone.utc)


async def get_valid_access_token(db: AsyncSession, account: ConnectedAccount) -> str:
    """Return a valid (non-expired) access token, refreshing silently if needed."""
    now = datetime.now(timezone.utc)
    expires = account.token_expires_at
    if expires:
        expires = (
            expires.replace(tzinfo=timezone.utc) if expires.tzinfo is None else expires
        )

    needs_refresh = expires is None or (expires - now) < timedelta(minutes=5)

    if not needs_refresh:
        return decrypt_token(account.access_token)

    if not account.refresh_token:
        account.is_active = False
        await db.flush()
        raise ValueError(
            f"Account {account.account_id} ({account.provider}) has no refresh token "
            "and the access token is expired. User must reconnect."
        )

    try:
        if account.provider == "google":
            return await _refresh_google(db, account)
        return await _refresh_microsoft(db, account)
    except Exception as exc:
        log.warning(
            "calendar.token_refresh_failed",
            account_id=account.account_id,
            provider=account.provider,
            error=str(exc),
        )
        account.is_active = False
        await db.flush()
        raise


# ── Connected account CRUD ────────────────────────────────────────────────────


async def get_connected_accounts(
    db: AsyncSession, user_id: uuid.UUID
) -> list[ConnectedAccount]:
    result = await db.execute(
        select(ConnectedAccount)
        .where(
            ConnectedAccount.user_id == user_id,
            ConnectedAccount.is_active.is_(True),
        )
        .order_by(ConnectedAccount.created_at)
    )
    return list(result.scalars().all())


async def get_account_or_404(
    db: AsyncSession, account_id: uuid.UUID, user_id: uuid.UUID
) -> ConnectedAccount:
    result = await db.execute(
        select(ConnectedAccount).where(ConnectedAccount.account_id == account_id)
    )
    account = result.scalar_one_or_none()
    if account is None:
        raise NotFoundError(f"Connected account {account_id} not found.")
    if account.user_id != user_id:
        raise ForbiddenError("You do not own this connected account.")
    return account


async def upsert_connected_account(
    db: AsyncSession,
    user_id: uuid.UUID,
    provider: str,
    provider_user_id: str,
    provider_email: str,
    access_token: str,
    refresh_token: str | None,
    expires_in: int,
    scopes: str,
) -> ConnectedAccount:
    """Insert or update (by user+provider+email) a connected account."""
    result = await db.execute(
        select(ConnectedAccount).where(
            and_(
                ConnectedAccount.user_id == user_id,
                ConnectedAccount.provider == provider,
                ConnectedAccount.provider_email == provider_email,
            )
        )
    )
    account = result.scalar_one_or_none()

    if account is None:
        account = ConnectedAccount(
            user_id=user_id,
            provider=provider,
            provider_user_id=provider_user_id,
            provider_email=provider_email,
            access_token=encrypt_token(access_token),
            refresh_token=encrypt_token(refresh_token) if refresh_token else None,
            token_expires_at=datetime.now(timezone.utc) + timedelta(seconds=expires_in),
            scopes=scopes,
            is_active=True,
        )
        db.add(account)
    else:
        account.access_token = encrypt_token(access_token)
        if refresh_token:
            account.refresh_token = encrypt_token(refresh_token)
        account.token_expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=expires_in
        )
        account.scopes = scopes
        account.is_active = True
        account.updated_at = datetime.now(timezone.utc)

    await db.flush()
    await db.refresh(account)
    return account


async def disconnect_account(
    db: AsyncSession, account_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    account = await get_account_or_404(db, account_id, user_id)
    # Zero-out tokens so they cannot be used even if the row is later inspected
    account.is_active = False
    account.access_token = ""
    account.refresh_token = None
    account.updated_at = datetime.now(timezone.utc)
    await db.flush()


# ── Event normalisation ───────────────────────────────────────────────────────


def _parse_google_datetime(dt_dict: dict[str, Any]) -> datetime:
    dt_str = dt_dict.get("dateTime") or dt_dict.get("date", "")
    if "T" in dt_str:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    # All-day event — treat as midnight UTC
    return datetime.fromisoformat(dt_str).replace(tzinfo=timezone.utc)


def _normalize_google(
    raw: dict[str, Any],
    account_id: uuid.UUID,
    user_id: uuid.UUID,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return (event_fields, participants_list) from a Google Calendar event."""
    organizer = raw.get("organizer", {})

    # Prefer Hangouts/Meet link; fall back to first conference entry-point
    meeting_link: str | None = raw.get("hangoutLink")
    if not meeting_link:
        entry_points = raw.get("conferenceData", {}).get("entryPoints", [])
        video_ep = next(
            (ep for ep in entry_points if ep.get("entryPointType") == "video"), None
        )
        if video_ep:
            meeting_link = video_ep.get("uri")

    participants = [
        {
            "email": att.get("email"),
            "name": att.get("displayName"),
            "response_status": att.get("responseStatus"),
            "is_organizer": att.get("email") == organizer.get("email"),
        }
        for att in raw.get("attendees", [])
    ]

    return (
        {
            "account_id": account_id,
            "user_id": user_id,
            "external_event_id": raw["id"],
            "platform": "google",
            "title": raw.get("summary"),
            "description": raw.get("description"),
            "start_time": _parse_google_datetime(raw.get("start", {})),
            "end_time": _parse_google_datetime(raw.get("end", {})),
            "meeting_link": meeting_link,
            "organizer_email": organizer.get("email"),
            "organizer_name": organizer.get("displayName"),
            "status": raw.get("status"),
        },
        participants,
    )


def _parse_ms_datetime(dt_obj: dict[str, Any]) -> datetime:
    dt_str = dt_obj.get("dateTime", "")
    dt = datetime.fromisoformat(
        dt_str.replace("Z", "+00:00") if dt_str.endswith("Z") else dt_str
    )
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _normalize_microsoft(
    raw: dict[str, Any],
    account_id: uuid.UUID,
    user_id: uuid.UUID,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return (event_fields, participants_list) from a Microsoft Graph event."""
    organizer_ea = raw.get("organizer", {}).get("emailAddress", {})
    online_mtg = raw.get("onlineMeeting") or {}
    meeting_link: str | None = online_mtg.get("joinUrl") or raw.get("webLink")

    participants = []
    for att in raw.get("attendees", []):
        ea = att.get("emailAddress", {})
        participants.append(
            {
                "email": ea.get("address"),
                "name": ea.get("name"),
                "response_status": att.get("status", {}).get("response"),
                "is_organizer": ea.get("address", "").lower()
                == organizer_ea.get("address", "").lower(),
            }
        )

    return (
        {
            "account_id": account_id,
            "user_id": user_id,
            "external_event_id": raw["id"],
            "platform": "microsoft",
            "title": raw.get("subject"),
            "description": raw.get("bodyPreview"),
            "start_time": _parse_ms_datetime(raw.get("start", {})),
            "end_time": _parse_ms_datetime(raw.get("end", {})),
            "meeting_link": meeting_link,
            "organizer_email": organizer_ea.get("address"),
            "organizer_name": organizer_ea.get("name"),
            "status": "cancelled" if raw.get("isCancelled") else "confirmed",
        },
        participants,
    )


# ── Sync engine ───────────────────────────────────────────────────────────────


async def sync_account(
    db: AsyncSession,
    account: ConnectedAccount,
    days_past: int = 30,
    days_future: int = 60,
) -> dict[str, int]:
    """Fetch and upsert events for one connected account.

    Returns a dict with ``new``, ``updated``, and ``completed`` counts.
    """
    now = datetime.now(timezone.utc)
    time_min = now - timedelta(days=days_past)
    time_max = now + timedelta(days=days_future)

    try:
        access_token = await get_valid_access_token(db, account)
    except Exception:
        return {"new": 0, "updated": 0, "completed": 0}

    try:
        if account.provider == "google":
            from app.integrations.google_calendar.client import \
                GoogleCalendarClient  # noqa: PLC0415

            gc = GoogleCalendarClient(
                settings.GOOGLE_CLIENT_ID,
                settings.GOOGLE_CLIENT_SECRET,
                f"{settings.BACKEND_URL}/api/calendar/google/callback",
            )
            raw_events = await gc.list_events(
                access_token, time_min=time_min, time_max=time_max
            )
            normalizer = _normalize_google
        else:
            from app.integrations.microsoft_graph.client import \
                MicrosoftGraphClient  # noqa: PLC0415

            mc = MicrosoftGraphClient(
                settings.MICROSOFT_CLIENT_ID,
                settings.MICROSOFT_CLIENT_SECRET,
                f"{settings.BACKEND_URL}/api/calendar/microsoft/callback",
            )
            raw_events = await mc.list_events(
                access_token, start_dt=time_min, end_dt=time_max
            )
            normalizer = _normalize_microsoft
    except Exception as exc:
        log.error(
            "calendar.sync.fetch_failed",
            account_id=account.account_id,
            provider=account.provider,
            error=str(exc),
        )
        return {"new": 0, "updated": 0, "completed": 0}

    new_count = updated_count = completed_count = 0

    for raw in raw_events:
        event_fields, participants = normalizer(
            raw, account.account_id, account.user_id
        )

        result = await db.execute(
            select(CalendarEvent).where(
                CalendarEvent.account_id == account.account_id,
                CalendarEvent.external_event_id == event_fields["external_event_id"],
            )
        )
        event = result.scalar_one_or_none()

        if event is None:
            event = CalendarEvent(**event_fields)
            db.add(event)
            await db.flush()  # get event_id before inserting participants
            for p in participants:
                db.add(CalendarParticipant(event_id=event.event_id, **p))
            new_count += 1
        else:
            # Only update mutable fields; preserve processed flag
            for field in (
                "title",
                "description",
                "start_time",
                "end_time",
                "meeting_link",
                "status",
                "organizer_email",
                "organizer_name",
            ):
                setattr(event, field, event_fields[field])
            event.last_synced_at = now
            event.updated_at = now
            updated_count += 1

        # Mark completed if past and not cancelled
        if event_fields["end_time"] < now and event_fields.get("status") != "cancelled":
            if not event.is_completed:
                event.is_completed = True
                completed_count += 1

    account.updated_at = now
    await db.flush()

    log.info(
        "calendar.sync.account_done",
        account_id=account.account_id,
        provider=account.provider,
        new=new_count,
        updated=updated_count,
        completed=completed_count,
    )
    return {"new": new_count, "updated": updated_count, "completed": completed_count}


async def sync_all_for_user(db: AsyncSession, user_id: uuid.UUID) -> dict[str, int]:
    """Sync every active connected account for a user; aggregate counts."""
    accounts = await get_connected_accounts(db, user_id)
    totals = {
        "synced_accounts": 0,
        "new_events": 0,
        "updated_events": 0,
        "completed_detected": 0,
    }
    for account in accounts:
        counts = await sync_account(db, account)
        totals["synced_accounts"] += 1
        totals["new_events"] += counts["new"]
        totals["updated_events"] += counts["updated"]
        totals["completed_detected"] += counts["completed"]
    return totals


# ── Event queries ─────────────────────────────────────────────────────────────


async def list_events(
    db: AsyncSession,
    user_id: uuid.UUID,
    page: int = 1,
    page_size: int = 50,
    filter_: str | None = None,
) -> tuple[list[CalendarEvent], int, int, int]:
    """Return (events, total, upcoming_count, past_count)."""
    now = datetime.now(timezone.utc)
    base_q = select(CalendarEvent).where(
        CalendarEvent.user_id == user_id,
        CalendarEvent.status != "cancelled",
    )

    if filter_ == "upcoming":
        base_q = base_q.where(CalendarEvent.end_time >= now)
    elif filter_ == "past":
        base_q = base_q.where(CalendarEvent.end_time < now)

    total_res = await db.execute(select(func.count()).select_from(base_q.subquery()))
    total = total_res.scalar_one()

    upcoming_res = await db.execute(
        select(func.count()).select_from(
            select(CalendarEvent)
            .where(CalendarEvent.user_id == user_id, CalendarEvent.end_time >= now)
            .subquery()
        )
    )
    upcoming_count = upcoming_res.scalar_one()

    rows = await db.execute(
        base_q.order_by(CalendarEvent.start_time.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    events = list(rows.scalars().all())
    return events, total, upcoming_count, total - upcoming_count


async def get_event_or_404(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> CalendarEvent:
    result = await db.execute(
        select(CalendarEvent).where(CalendarEvent.event_id == event_id)
    )
    event = result.scalar_one_or_none()
    if event is None:
        raise NotFoundError(f"Calendar event {event_id} not found.")
    if event.user_id != user_id:
        raise ForbiddenError("You do not own this calendar event.")
    return event


# ── Process completed event ───────────────────────────────────────────────────


async def promote_event_to_meeting(
    db: AsyncSession,
    event: CalendarEvent,
    user_id: uuid.UUID,
) -> uuid.UUID:
    """Create a platform Meeting record from this calendar event.

    Returns the new meeting_id so the caller can redirect to /meetings/:id.
    """
    from app.common.enums import MeetingStatus, MeetingType  # noqa: PLC0415
    from app.modules.attendance.models import Attendance  # noqa: PLC0415
    from app.modules.meetings.models import Meeting  # noqa: PLC0415

    if event.linked_meeting_id:
        return event.linked_meeting_id

    meeting = Meeting(
        title=event.title or "Calendar meeting",
        organizer_id=user_id,
        meeting_type=MeetingType.UPLOADED.value,
        status=MeetingStatus.PENDING.value,
    )
    db.add(meeting)
    await db.flush()

    # Copy participants → attendance
    for p in event.participants:
        if p.email:
            db.add(
                Attendance(
                    meeting_id=meeting.meeting_id,
                    email=p.email,
                    name=p.name,
                    source="calendar_invite",
                )
            )

    event.linked_meeting_id = meeting.meeting_id
    event.processed = True
    event.updated_at = datetime.now(timezone.utc)
    await db.flush()

    log.info(
        "calendar.event_promoted",
        event_id=event.event_id,
        meeting_id=meeting.meeting_id,
    )
    return meeting.meeting_id
