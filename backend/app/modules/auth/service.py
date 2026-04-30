"""Auth business logic — registration, login, token pair creation."""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import UserRole
from app.core.exceptions import (ConflictError, UnauthorizedError,
                                 ValidationError)
from app.core.security import (create_access_token, create_refresh_token,
                               generate_secure_token, hash_password,
                               verify_password)
from app.modules.auth.models import EmailVerificationToken, User
from app.modules.auth.schemas import (RegisterRequest, TokenResponse,
                                      UserResponse)

_VERIFICATION_TOKEN_HOURS = 24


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
    await db.flush()  # populate server-side defaults (user_id, created_at)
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


async def create_verification_token(db: AsyncSession, user_id: uuid.UUID) -> str:
    """Generate and store a fresh email verification token. Returns the raw token string."""
    token_str = generate_secure_token()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=_VERIFICATION_TOKEN_HOURS)
    db.add(
        EmailVerificationToken(
            user_id=user_id,
            token=token_str,
            expires_at=expires_at,
        )
    )
    await db.flush()
    return token_str


async def verify_email_token(db: AsyncSession, token_str: str) -> User:
    """Validate the token, mark it used, set user.email_verified=True. Returns the user."""
    result = await db.execute(
        select(EmailVerificationToken).where(EmailVerificationToken.token == token_str)
    )
    token = result.scalar_one_or_none()

    if not token:
        raise ValidationError("Verification link is invalid.")
    if token.used_at is not None:
        raise ValidationError("Verification link has already been used.")
    if token.expires_at < datetime.now(timezone.utc):
        raise ValidationError(
            "Verification link has expired. Please request a new one."
        )

    token.used_at = datetime.now(timezone.utc)

    user = await get_user_by_id(db, token.user_id)
    if user is None:
        raise ValidationError("User not found.")

    user.email_verified = True
    await db.flush()
    return user


async def get_or_create_social_user(
    db: AsyncSession,
    *,
    email: str,
    name: str,
) -> User:
    """Find an existing user by email or create one for social (Firebase) login.

    Social users have no hashed_password (``None``) — they can only sign in
    via the Firebase popup flow.  New social accounts receive the ORGANIZER
    role so they can immediately create and manage meetings.
    """
    user = await get_user_by_email(db, email)
    if user:
        return user

    user = User(
        name=name,
        email=email,
        hashed_password=None,
        role=UserRole.ORGANIZER.value,
        email_verified=True,  # Firebase already verified this email
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


def create_token_pair(user: User) -> TokenResponse:
    """Issue a new access + refresh token pair for *user*."""
    subject = str(user.user_id)
    return TokenResponse(
        access_token=create_access_token({"sub": subject}),
        refresh_token=create_refresh_token({"sub": subject}),
        user=UserResponse.model_validate(user),
    )
