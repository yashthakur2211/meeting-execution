"""Auth business logic — registration, login, token pair creation."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from app.modules.auth.models import User
from app.modules.auth.schemas import RegisterRequest, TokenResponse, UserResponse


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    """Return the User with *email*, or ``None`` if not found."""
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    """Return the User with *user_id*, or ``None`` if not found."""
    result = await db.execute(select(User).where(User.user_id == user_id))
    return result.scalar_one_or_none()


async def register_user(db: AsyncSession, payload: RegisterRequest) -> User:
    """Create a new user account.

    Raises:
        ConflictError: If the email is already registered.
    """
    existing = await get_user_by_email(db, payload.email)
    if existing:
        raise ConflictError(f"Email '{payload.email}' is already registered.")

    user = User(
        name=payload.name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    await db.flush()   # populate server-side defaults (user_id, created_at)
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User:
    """Verify credentials and return the matching User.

    Raises:
        UnauthorizedError: If email not found or password is wrong.
    """
    user = await get_user_by_email(db, email)
    if not user or not user.hashed_password:
        raise UnauthorizedError("Invalid email or password.")
    if not verify_password(password, user.hashed_password):
        raise UnauthorizedError("Invalid email or password.")
    if not user.is_active:
        raise UnauthorizedError("Account is disabled.")
    return user


def create_token_pair(user: User) -> TokenResponse:
    """Issue a new access + refresh token pair for *user*."""
    subject = str(user.user_id)
    return TokenResponse(
        access_token=create_access_token({"sub": subject}),
        refresh_token=create_refresh_token({"sub": subject}),
        user=UserResponse.model_validate(user),
    )
