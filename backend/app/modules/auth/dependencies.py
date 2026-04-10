"""Reusable FastAPI auth dependencies for injection across all modules."""

from typing import Annotated

from fastapi import Depends

from app.common.enums import UserRole
from app.core.exceptions import ForbiddenError
from app.core.security import get_current_user
from app.modules.auth.models import User


async def get_current_active_user(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Return the authenticated, active User.

    This is a typed wrapper around ``security.get_current_user`` so every
    module gets ``User`` instead of ``Any`` without repeating the import chain.
    """
    return user


async def require_organizer(
    user: Annotated[User, Depends(get_current_active_user)],
) -> User:
    """Ensure the caller has the ORGANIZER role.

    Raises:
        ForbiddenError: If the user's role is not ORGANIZER.
    """
    if user.role != UserRole.ORGANIZER:
        raise ForbiddenError("Only organisers can perform this action.")
    return user


# ── Annotated shortcuts (import these in routers) ─────────────────────────────
CurrentUser = Annotated[User, Depends(get_current_active_user)]
OrganizerUser = Annotated[User, Depends(require_organizer)]
