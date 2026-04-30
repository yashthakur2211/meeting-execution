"""User profile endpoints."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser, OrganizerUser
from app.modules.auth.schemas import UserResponse
from app.modules.users.schemas import (UpdateProfileRequest, UpdateRoleRequest,
                                       UserPublicResponse)
from app.modules.users.service import (deactivate_user, get_user_or_404,
                                       update_profile, update_role)

router = APIRouter(prefix="/users", tags=["users"])

DbDep = Annotated[AsyncSession, Depends(get_db)]


@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def get_my_profile(current_user: CurrentUser) -> UserResponse:
    """Return the full profile of the authenticated user."""
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def update_my_profile(
    payload: UpdateProfileRequest,
    current_user: CurrentUser,
    db: DbDep,
) -> UserResponse:
    """Update the authenticated user's name or email."""
    updated = await update_profile(db, current_user, payload)
    return UserResponse.model_validate(updated)


@router.get(
    "/{user_id}", response_model=UserPublicResponse, status_code=status.HTTP_200_OK
)
async def get_user(
    user_id: uuid.UUID, _current_user: CurrentUser, db: DbDep
) -> UserPublicResponse:
    """Return public profile of any user (requires auth)."""
    user = await get_user_or_404(db, user_id)
    return UserPublicResponse.model_validate(user)


@router.patch(
    "/{user_id}/role", response_model=UserResponse, status_code=status.HTTP_200_OK
)
async def change_user_role(
    user_id: uuid.UUID,
    payload: UpdateRoleRequest,
    _organizer: OrganizerUser,
    db: DbDep,
) -> UserResponse:
    """Change another user's role. Requires ORGANIZER role."""
    if user_id == _organizer.user_id:
        from app.core.exceptions import ForbiddenError  # noqa: PLC0415

        raise ForbiddenError("You cannot change your own role.")
    target = await get_user_or_404(db, user_id)
    updated = await update_role(db, target, payload)
    return UserResponse.model_validate(updated)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate(
    user_id: uuid.UUID,
    _organizer: OrganizerUser,
    db: DbDep,
) -> None:
    """Soft-delete a user (sets is_active=False). Requires ORGANIZER role."""
    target = await get_user_or_404(db, user_id)
    await deactivate_user(db, target)
