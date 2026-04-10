"""Attendance business logic — ICS parsing and attendee management."""

import uuid

from icalendar import Calendar
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import AttendanceSource
from app.core.logging import get_logger
from app.modules.attendance.models import Attendance
from app.modules.attendance.schemas import AttendeeCreate

log = get_logger(__name__)


def parse_ics_file(ics_bytes: bytes) -> list[AttendeeCreate]:
    """Extract attendees from a raw .ics calendar invite.

    Args:
        ics_bytes: Raw bytes of an ICS file.

    Returns:
        List of ``AttendeeCreate`` parsed from ATTENDEE properties.
        Returns an empty list if the file has no attendees.
    """
    try:
        cal = Calendar.from_ical(ics_bytes)
    except Exception as exc:  # noqa: BLE001
        log.warning("ics.parse.failed", error=str(exc))
        return []

    attendees: list[AttendeeCreate] = []
    for component in cal.walk():
        if component.name != "VEVENT":
            continue
        raw_attendees = component.get("ATTENDEE", [])
        # icalendar can return a single vCalAddress or a list
        if not isinstance(raw_attendees, list):
            raw_attendees = [raw_attendees]

        for attendee in raw_attendees:
            email = str(attendee).removeprefix("mailto:").lower().strip()
            if not email or "@" not in email:
                continue
            cn = str(component.get("CN", attendee.params.get("CN", "")))
            attendees.append(
                AttendeeCreate(
                    email=email,
                    name=cn or None,
                    source=AttendanceSource.CALENDAR_INVITE,
                )
            )

    log.info("ics.parsed", count=len(attendees))
    return attendees


def _find_col(headers: dict[str, int], *names: str) -> int | None:
    """Return the first matching column index, or None. Uses key existence (not truthiness)."""
    for name in names:
        if name in headers:
            return headers[name]
    return None


def parse_csv_file(content_bytes: bytes) -> list[AttendeeCreate]:
    """Parse a CSV file to extract attendee name/email pairs.

    Supports common column header variants:
    - Email: 'email', 'email address', 'e-mail', 'emailaddress'
    - Name:  'name', 'full name', 'display name', 'attendee'
    """
    import csv  # noqa: PLC0415
    import io   # noqa: PLC0415

    # Decode with BOM-safe codec (common in Excel-generated CSVs)
    text = content_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))

    attendees: list[AttendeeCreate] = []
    for row in reader:
        # Normalise header keys so we can do case-insensitive lookup
        norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        email = (
            norm.get("email")
            or norm.get("email address")
            or norm.get("e-mail")
            or norm.get("emailaddress")
            or ""
        )
        name = (
            norm.get("name")
            or norm.get("full name")
            or norm.get("display name")
            or norm.get("attendee")
            or None
        )
        if email and "@" in email:
            attendees.append(
                AttendeeCreate(
                    email=email.lower(),
                    name=name or None,
                    source=AttendanceSource.MANUAL_ENTRY,
                )
            )

    log.info("csv.parsed", count=len(attendees))
    return attendees


def parse_excel_file(content_bytes: bytes) -> list[AttendeeCreate]:
    """Parse an Excel (.xlsx) file to extract attendee name/email pairs.

    Searches the first 10 rows for a header row containing 'email',
    then reads all subsequent rows.
    """
    import io  # noqa: PLC0415

    from openpyxl import load_workbook  # noqa: PLC0415

    wb = load_workbook(io.BytesIO(content_bytes), data_only=True)
    ws = wb.active

    headers: dict[str, int] = {}
    header_row_idx: int | None = None

    for row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
        if row_idx > 10:
            break
        row_lower = [str(c).strip().lower() if c is not None else "" for c in row]
        # Stop at the first row that contains an email-like header
        if any(h in row_lower for h in ("email", "e-mail", "email address", "emailaddress")):
            header_row_idx = row_idx
            for col_idx, h in enumerate(row_lower):
                if h:
                    headers[h] = col_idx
            break

    if header_row_idx is None:
        log.warning("excel.no_header_found")
        return []

    email_col = _find_col(
        headers, "email", "email address", "e-mail", "emailaddress"
    )
    name_col = _find_col(headers, "name", "full name", "display name", "attendee")

    if email_col is None:
        log.warning("excel.no_email_column")
        return []

    attendees: list[AttendeeCreate] = []
    for row in ws.iter_rows(min_row=header_row_idx + 1, values_only=True):
        cell_val = row[email_col] if email_col < len(row) else None
        email = str(cell_val).strip().lower() if cell_val is not None else ""
        name: str | None = None
        if name_col is not None and name_col < len(row) and row[name_col] is not None:
            name = str(row[name_col]).strip() or None
        if email and "@" in email:
            attendees.append(
                AttendeeCreate(
                    email=email,
                    name=name,
                    source=AttendanceSource.MANUAL_ENTRY,
                )
            )

    log.info("excel.parsed", count=len(attendees))
    return attendees


async def upsert_attendees(
    db: AsyncSession,
    meeting_id: uuid.UUID,
    attendees: list[AttendeeCreate],
) -> list[Attendance]:
    """Insert attendees, skipping duplicates (same meeting + email).

    Args:
        db: Active async session.
        meeting_id: The meeting these attendees belong to.
        attendees: List of parsed or manually-entered attendees.

    Returns:
        All ``Attendance`` rows now associated with this meeting.
    """
    # Fetch existing emails to avoid duplicates
    result = await db.execute(
        select(Attendance.email).where(Attendance.meeting_id == meeting_id)
    )
    existing_emails: set[str] = {row[0].lower() for row in result.fetchall()}

    new_rows: list[Attendance] = []
    for a in attendees:
        if a.email.lower() in existing_emails:
            continue
        row = Attendance(
            meeting_id=meeting_id,
            name=a.name,
            email=a.email.lower(),
            source=a.source.value,
        )
        db.add(row)
        new_rows.append(row)
        existing_emails.add(a.email.lower())

    if new_rows:
        await db.flush()

    # Return all rows for this meeting
    all_rows = await db.execute(
        select(Attendance).where(Attendance.meeting_id == meeting_id)
    )
    return list(all_rows.scalars().all())


async def list_attendees(db: AsyncSession, meeting_id: uuid.UUID) -> list[Attendance]:
    result = await db.execute(
        select(Attendance).where(Attendance.meeting_id == meeting_id)
    )
    return list(result.scalars().all())
