"""Subscription endpoints."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.subscription import service
from app.modules.subscription.schemas import (
    CurrentSubscriptionOut,
    FeatureCheckOut,
    FeatureCheckRequest,
    PlanOut,
    SubscriptionOut,
    UpgradeRequest,
    UsageSummaryOut,
)

router = APIRouter(prefix="/subscription", tags=["subscription"])

DbDep = Annotated[AsyncSession, Depends(get_db)]
UserDep = Annotated[User, Depends(get_current_user)]


@router.get("/current", response_model=CurrentSubscriptionOut)
async def get_current_subscription(current_user: UserDep, db: DbDep) -> CurrentSubscriptionOut:
    """Return the user's active subscription, plan details, and current-period usage."""
    sub, plan = await service.get_active_subscription(db, current_user.user_id)
    usage = await service.get_usage_summary(db, current_user.user_id)
    return CurrentSubscriptionOut(
        subscription=SubscriptionOut.model_validate(sub),
        plan=PlanOut.model_validate(plan),
        usage=usage,
    )


@router.get("/usage", response_model=UsageSummaryOut)
async def get_usage(current_user: UserDep, db: DbDep) -> UsageSummaryOut:
    """Return usage counters for the current billing period."""
    return await service.get_usage_summary(db, current_user.user_id)


@router.get("/plans", response_model=list[PlanOut])
async def get_plans(db: DbDep) -> list[PlanOut]:
    """Return all available plans (public — no auth required)."""
    plans = await service.list_plans(db)
    return [PlanOut.model_validate(p) for p in plans]


@router.post("/mock-upgrade", response_model=SubscriptionOut)
async def mock_upgrade(
    payload: UpgradeRequest,
    current_user: UserDep,
    db: DbDep,
) -> SubscriptionOut:
    """Simulate a plan upgrade instantly (no payment processing)."""
    sub = await service.mock_upgrade_plan(db, current_user.user_id, payload.plan_id, payload.billing_cycle)
    return SubscriptionOut.model_validate(sub)


@router.post("/mock-downgrade", response_model=SubscriptionOut)
async def mock_downgrade(
    payload: UpgradeRequest,
    current_user: UserDep,
    db: DbDep,
) -> SubscriptionOut:
    """Simulate a plan downgrade instantly (no payment processing)."""
    sub = await service.mock_downgrade_plan(db, current_user.user_id, payload.plan_id)
    return SubscriptionOut.model_validate(sub)


@router.post("/check-feature", response_model=FeatureCheckOut)
async def check_feature(
    payload: FeatureCheckRequest,
    current_user: UserDep,
    db: DbDep,
) -> FeatureCheckOut:
    """Check whether the user's current plan includes a specific feature."""
    _, plan = await service.get_active_subscription(db, current_user.user_id)
    allowed = await service.check_feature_access(db, current_user.user_id, payload.feature)
    return FeatureCheckOut(feature=payload.feature, allowed=allowed, plan_id=plan.id)
