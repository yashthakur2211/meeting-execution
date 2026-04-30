"""Subscription business logic — mock-first, Stripe-ready."""

import uuid
from datetime import datetime, timezone, timedelta
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.subscription.models import Plan, Subscription, UsageRecord, UpgradeEvent
from app.modules.subscription.schemas import UsageSummaryOut


# ── Helpers ───────────────────────────────────────────────────────────────────

def _period_start() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _period_end(start: datetime) -> datetime:
    # First day of next month
    if start.month == 12:
        return start.replace(year=start.year + 1, month=1)
    return start.replace(month=start.month + 1)


def _unlimited(value: int) -> bool:
    return value == -1


# ── Core lookups ──────────────────────────────────────────────────────────────

async def get_plan(db: AsyncSession, plan_id: str) -> Plan:
    result = await db.execute(select(Plan).where(Plan.id == plan_id))
    plan = result.scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    return plan


async def list_plans(db: AsyncSession) -> list[Plan]:
    result = await db.execute(select(Plan).order_by(Plan.price_monthly))
    return list(result.scalars().all())


async def get_active_subscription(db: AsyncSession, user_id: uuid.UUID) -> tuple[Subscription, Plan]:
    """Return the user's active subscription and plan. Auto-provisions free plan if missing."""
    result = await db.execute(
        select(Subscription)
        .where(Subscription.user_id == user_id, Subscription.status == "active")
        .order_by(Subscription.created_at.desc())
    )
    sub = result.scalar_one_or_none()

    if sub is None:
        sub = await _provision_free(db, user_id)

    plan = await get_plan(db, sub.plan_id)
    return sub, plan


async def _provision_free(db: AsyncSession, user_id: uuid.UUID) -> Subscription:
    """Create a free-plan subscription for a new user."""
    now = datetime.now(timezone.utc)
    sub = Subscription(
        user_id=user_id,
        plan_id="free",
        status="active",
        billing_cycle="mock",
        seats=1,
        current_period_start=now,
        current_period_end=now + timedelta(days=30),
    )
    db.add(sub)
    await db.flush()
    await db.refresh(sub)
    return sub


# ── Usage record ──────────────────────────────────────────────────────────────

async def get_or_create_usage(db: AsyncSession, user_id: uuid.UUID, sub_id: uuid.UUID) -> UsageRecord:
    """Get (or create) the usage record for the current billing period."""
    period_start = _period_start()
    result = await db.execute(
        select(UsageRecord)
        .where(UsageRecord.user_id == user_id, UsageRecord.period_start == period_start)
    )
    record = result.scalar_one_or_none()
    if record is None:
        record = UsageRecord(
            user_id=user_id,
            subscription_id=sub_id,
            period_start=period_start,
            period_end=_period_end(period_start),
        )
        db.add(record)
        await db.flush()
        await db.refresh(record)
    return record


async def _count_meetings_this_period(db: AsyncSession, user_id: uuid.UUID, period_start: datetime) -> int:
    """Live count of non-cancelled, non-failed meetings created this billing period."""
    from app.modules.meetings.models import Meeting  # noqa: PLC0415
    EXCLUDED = ("cancelled", "processing_failed")
    result = await db.execute(
        select(func.count(Meeting.meeting_id)).where(
            Meeting.organizer_id == user_id,
            Meeting.created_at >= period_start,
            Meeting.status.not_in(EXCLUDED),
        )
    )
    return result.scalar_one() or 0


async def get_usage_summary(db: AsyncSession, user_id: uuid.UUID) -> UsageSummaryOut:
    sub, plan = await get_active_subscription(db, user_id)
    usage = await get_or_create_usage(db, user_id, sub.id)
    # Derive meetings_used live so cancelled/failed meetings are never counted.
    meetings_used = await _count_meetings_this_period(db, user_id, _period_start())
    return UsageSummaryOut(
        meetings_used=meetings_used,
        meetings_limit=plan.meetings_per_month,
        audio_minutes_used=usage.audio_minutes_used,
        audio_minutes_limit=plan.max_audio_minutes,
        tasks_created=usage.tasks_created,
        tasks_limit=plan.max_tasks_per_meeting,
        emails_sent=usage.emails_sent,
        api_calls_used=usage.api_calls_used,
        api_calls_limit=plan.api_calls_per_month,
        storage_mb_used=usage.storage_mb_used,
        period_start=usage.period_start,
        period_end=usage.period_end,
    )


# ── Quota checks ──────────────────────────────────────────────────────────────

async def check_meeting_quota(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Raise 429 if the user has hit their monthly meeting limit."""
    sub, plan = await get_active_subscription(db, user_id)
    if _unlimited(plan.meetings_per_month):
        return
    meetings_used = await _count_meetings_this_period(db, user_id, _period_start())
    if meetings_used >= plan.meetings_per_month:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Monthly meeting limit reached ({plan.meetings_per_month} meetings). "
                "Upgrade your plan to create more meetings."
            ),
        )


async def check_audio_quota(db: AsyncSession, user_id: uuid.UUID, file_size_bytes: int) -> None:
    """Raise 429 if uploading this file would exceed the monthly audio-minutes limit.

    Estimates duration as 1 MB ≈ 1 minute (conservative for compressed audio).
    """
    sub, plan = await get_active_subscription(db, user_id)
    if _unlimited(plan.max_audio_minutes):
        return
    estimated_minutes = max(1, ceil(file_size_bytes / 1_000_000))
    usage = await get_or_create_usage(db, user_id, sub.id)
    if usage.audio_minutes_used + estimated_minutes > plan.max_audio_minutes:
        remaining = max(0, plan.max_audio_minutes - usage.audio_minutes_used)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Audio minutes limit reached ({plan.max_audio_minutes} min/month). "
                f"You have {remaining} minute(s) remaining. "
                "Upgrade your plan to process more audio."
            ),
        )


async def check_tasks_quota(db: AsyncSession, user_id: uuid.UUID, new_count: int = 1) -> None:
    """Raise 429 if creating new_count tasks would exceed the monthly tasks limit."""
    sub, plan = await get_active_subscription(db, user_id)
    if _unlimited(plan.max_tasks_per_meeting):
        return
    usage = await get_or_create_usage(db, user_id, sub.id)
    if usage.tasks_created + new_count > plan.max_tasks_per_meeting:
        remaining = max(0, plan.max_tasks_per_meeting - usage.tasks_created)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Monthly task limit reached ({plan.max_tasks_per_meeting} tasks). "
                f"You have {remaining} task slot(s) remaining. "
                "Upgrade your plan to extract more tasks."
            ),
        )


async def check_feature_access(db: AsyncSession, user_id: uuid.UUID, feature: str) -> bool:
    """Return True if the user's plan includes the given feature flag."""
    _, plan = await get_active_subscription(db, user_id)
    return bool(getattr(plan, f"feature_{feature}", False))


async def check_file_size(db: AsyncSession, user_id: uuid.UUID, file_size_mb: float) -> None:
    """Raise 413 if file exceeds the plan's max file size."""
    _, plan = await get_active_subscription(db, user_id)
    if _unlimited(plan.max_file_size_mb):
        return
    if file_size_mb > plan.max_file_size_mb:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"File size ({file_size_mb:.1f} MB) exceeds your plan limit "
                f"({plan.max_file_size_mb} MB). Upgrade to upload larger files."
            ),
        )


# ── Usage mutations ───────────────────────────────────────────────────────────

async def get_task_slots_remaining(db: AsyncSession, user_id: uuid.UUID) -> int:
    """Return the number of additional tasks the user can create this period (-1 = unlimited)."""
    sub, plan = await get_active_subscription(db, user_id)
    if _unlimited(plan.max_tasks_per_meeting):
        return -1
    usage = await get_or_create_usage(db, user_id, sub.id)
    return max(0, plan.max_tasks_per_meeting - usage.tasks_created)


async def increment_audio_minutes(db: AsyncSession, user_id: uuid.UUID, file_size_bytes: int) -> None:
    """Increment audio_minutes_used by an estimate of 1 MB ≈ 1 minute."""
    minutes = max(1, ceil(file_size_bytes / 1_000_000))
    sub, _ = await get_active_subscription(db, user_id)
    usage = await get_or_create_usage(db, user_id, sub.id)
    usage.audio_minutes_used += minutes
    usage.updated_at = datetime.now(timezone.utc)
    await db.flush()


async def increment_tasks(db: AsyncSession, user_id: uuid.UUID, count: int = 1) -> None:
    sub, _ = await get_active_subscription(db, user_id)
    usage = await get_or_create_usage(db, user_id, sub.id)
    usage.tasks_created += count
    usage.updated_at = datetime.now(timezone.utc)
    await db.flush()


async def increment_emails(db: AsyncSession, user_id: uuid.UUID, count: int = 1) -> None:
    sub, _ = await get_active_subscription(db, user_id)
    usage = await get_or_create_usage(db, user_id, sub.id)
    usage.emails_sent += count
    usage.updated_at = datetime.now(timezone.utc)
    await db.flush()


# ── Plan changes (mock — no Stripe) ──────────────────────────────────────────

async def mock_upgrade_plan(
    db: AsyncSession,
    user_id: uuid.UUID,
    to_plan_id: str,
    billing_cycle: str = "mock",
) -> Subscription:
    sub, plan = await get_active_subscription(db, user_id)
    new_plan = await get_plan(db, to_plan_id)

    # Record the event
    event = UpgradeEvent(
        user_id=user_id,
        from_plan=sub.plan_id,
        to_plan=to_plan_id,
        trigger_event="manual",
        converted=True,
    )
    db.add(event)

    now = datetime.now(timezone.utc)
    sub.plan_id = to_plan_id
    sub.billing_cycle = billing_cycle
    sub.status = "active"
    sub.updated_at = now
    sub.current_period_start = now
    sub.current_period_end = now + timedelta(days=30)

    await db.flush()
    await db.refresh(sub)
    return sub


async def mock_downgrade_plan(
    db: AsyncSession,
    user_id: uuid.UUID,
    to_plan_id: str,
) -> Subscription:
    return await mock_upgrade_plan(db, user_id, to_plan_id, "mock")
