"""User profile business logic."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.auth.models import User
from app.modules.users.schemas import UpdateProfileRequest, UpdateRoleRequest


async def get_user_or_404(db: AsyncSession, user_id: uuid.UUID) -> User:
    """Return User by id or raise NotFoundError."""
    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFoundError(f"User {user_id} not found.")
    return user


async def update_profile(
    db: AsyncSession,
    user: User,
    payload: UpdateProfileRequest,
) -> User:
    """Update mutable profile fields on *user*.

    Raises:
        ConflictError: If the new email is already taken by another user.
    """
    if payload.email and payload.email != user.email:
        result = await db.execute(select(User).where(User.email == payload.email))
        if result.scalar_one_or_none():
            raise ConflictError(f"Email '{payload.email}' is already in use.")
        user.email = payload.email

    if payload.name:
        user.name = payload.name

    await db.flush()
    await db.refresh(user)
    return user


async def update_role(
    db: AsyncSession,
    target_user: User,
    payload: UpdateRoleRequest,
) -> User:
    """Change *target_user*'s role (organizer-only action)."""
    target_user.role = payload.role.value
    await db.flush()
    await db.refresh(target_user)
    return target_user


async def deactivate_user(db: AsyncSession, target_user: User) -> User:
    """Soft-delete: set is_active=False."""
    target_user.is_active = False
    await db.flush()
    await db.refresh(target_user)
    return target_user
