"""FastAPI dependency wrappers for subscription quota and feature enforcement."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.subscription import service


DbDep = Annotated[AsyncSession, Depends(get_db)]
UserDep = Annotated[User, Depends(get_current_user)]


async def require_meeting_quota(
    current_user: UserDep,
    db: DbDep,
) -> None:
    """Dependency: raises 429 if the user has hit their monthly meeting limit."""
    await service.check_meeting_quota(db, current_user.user_id)


async def require_email_followups(
    current_user: UserDep,
    db: DbDep,
) -> None:
    """Dependency: raises 403 if the user's plan does not include email follow-ups."""
    from fastapi import HTTPException, status  # noqa: PLC0415
    allowed = await service.check_feature_access(db, current_user.user_id, "email_followups")
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email follow-ups require a Pro plan or higher.",
        )


async def require_api_access(
    current_user: UserDep,
    db: DbDep,
) -> None:
    """Dependency: raises 403 if the user's plan does not include API access."""
    from fastapi import HTTPException, status  # noqa: PLC0415
    allowed = await service.check_feature_access(db, current_user.user_id, "api_access")
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API access requires a Max plan or higher.",
        )


# Annotated shortcuts
MeetingQuota = Annotated[None, Depends(require_meeting_quota)]
