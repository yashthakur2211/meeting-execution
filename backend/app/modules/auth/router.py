"""Auth endpoints — register, login, refresh, logout, me."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.security import decode_token
from app.core.token_blocklist import is_jti_revoked, revoke_jti
from app.modules.auth.dependencies import CurrentUser
from app.modules.auth.schemas import (LoginRequest, LogoutRequest,
                                      RefreshRequest, RegisterRequest,
                                      ResendVerificationRequest,
                                      SocialLoginRequest, TokenResponse,
                                      UserResponse)
from app.modules.auth.service import (authenticate_user, create_token_pair,
                                      create_verification_token,
                                      get_or_create_social_user,
                                      get_user_by_email, get_user_by_id,
                                      register_user, verify_email_token)

router = APIRouter(prefix="/auth", tags=["auth"])
DbDep = Annotated[AsyncSession, Depends(get_db)]

_limiter = Limiter(key_func=get_remote_address)


@router.post("/register", status_code=status.HTTP_201_CREATED)
@_limiter.limit("10/minute")
async def register(request: Request, payload: RegisterRequest, db: DbDep) -> dict:
    """Create a new account and send a verification email.

    Returns a plain message — no tokens are issued until the email is verified.
    """
    from app.config.settings import settings as _settings  # noqa: PLC0415
    from app.integrations.email.client import (EmailMessage,  # noqa: PLC0415
                                               email_client)
    from app.integrations.email.templates import \
        render_verification_email  # noqa: PLC0415

    user = await register_user(db, payload)
    token_str = await create_verification_token(db, user.user_id)
    await db.commit()

    verify_url = f"{_settings.FRONTEND_URL}/verify-email?token={token_str}"
    html, plain = render_verification_email(name=user.name, verify_url=verify_url)
    try:
        await email_client.send(
            EmailMessage(
                to=user.email,
                subject="Verify your MeetExec email address",
                html=html,
                text=plain,
            )
        )
    except Exception:  # noqa: BLE001
        pass  # Don't fail registration if email sending fails

    return {
        "message": f"Verification email sent to {user.email}. Please check your inbox."
    }


@router.post("/resend-verification", status_code=status.HTTP_200_OK)
@_limiter.limit("5/minute")
async def resend_verification(
    request: Request, payload: ResendVerificationRequest, db: DbDep
) -> dict:
    """Resend the verification email for an unverified account."""
    from app.config.settings import settings as _settings  # noqa: PLC0415
    from app.integrations.email.client import (EmailMessage,  # noqa: PLC0415
                                               email_client)
    from app.integrations.email.templates import \
        render_verification_email  # noqa: PLC0415

    user = await get_user_by_email(db, payload.email)
    # Always return success — don't reveal whether the email is registered
    if user and not user.email_verified:
        token_str = await create_verification_token(db, user.user_id)
        await db.commit()
        verify_url = f"{_settings.FRONTEND_URL}/verify-email?token={token_str}"
        html, plain = render_verification_email(name=user.name, verify_url=verify_url)
        try:
            await email_client.send(
                EmailMessage(
                    to=user.email,
                    subject="Verify your MeetExec email address",
                    html=html,
                    text=plain,
                )
            )
        except Exception:  # noqa: BLE001
            pass

    return {
        "message": "If that email is registered and unverified, a new link has been sent."
    }


@router.get(
    "/verify-email", response_model=TokenResponse, status_code=status.HTTP_200_OK
)
async def verify_email(token: str, db: DbDep) -> TokenResponse:
    """Verify an email address from the link sent after registration.

    Marks the account as verified and returns a token pair so the user
    is automatically logged in after clicking the link.
    """
    user = await verify_email_token(db, token)
    await db.commit()
    return create_token_pair(user)


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
@_limiter.limit("10/minute")
async def login(request: Request, payload: LoginRequest, db: DbDep) -> TokenResponse:
    """Authenticate with email + password and return a token pair."""
    from fastapi import HTTPException as _HTTPException  # noqa: PLC0415

    user = await authenticate_user(db, payload.email, payload.password)

    if not user.email_verified:
        raise _HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "EMAIL_NOT_VERIFIED", "email": user.email},
        )

    return create_token_pair(user)


@router.post("/refresh", response_model=TokenResponse, status_code=status.HTTP_200_OK)
@_limiter.limit("30/minute")
async def refresh(
    request: Request, payload: RefreshRequest, db: DbDep
) -> TokenResponse:
    """Exchange a valid refresh token for a new access + refresh token pair (rotation).

    The old refresh token's ``jti`` is added to the Redis blocklist so it
    cannot be reused even if intercepted before expiry.
    """
    token_data = decode_token(payload.refresh_token)

    if token_data.get("type") != "refresh":
        raise UnauthorizedError("Provided token is not a refresh token.")

    # Check blocklist — rejects revoked tokens (logged-out sessions, prior rotations)
    jti: str | None = token_data.get("jti")
    if jti and is_jti_revoked(jti):
        raise UnauthorizedError("Refresh token has been revoked.")

    import uuid  # noqa: PLC0415

    try:
        user_id = uuid.UUID(token_data["sub"])
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid token payload.") from exc

    user = await get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive.")

    new_token_pair = create_token_pair(user)

    # Revoke the consumed refresh token (rotation — one-time use)
    if jti:
        exp = token_data.get("exp", 0)
        remaining_ttl = max(1, int(exp - datetime.now(UTC).timestamp()))
        revoke_jti(jti, remaining_ttl)

    return new_token_pair


@router.post("/social", response_model=TokenResponse, status_code=status.HTTP_200_OK)
@_limiter.limit("20/minute")
async def social_login(
    request: Request, payload: SocialLoginRequest, db: DbDep
) -> TokenResponse:
    """Exchange a Firebase ID token for an app JWT pair.

    Verifies the token with Google's tokeninfo endpoint (no firebase-admin
    dependency needed), then finds or creates a local user by email and
    returns a standard access + refresh token pair.
    """
    import httpx  # noqa: PLC0415

    from app.config.settings import settings as _settings  # noqa: PLC0415
    from app.core.logging import get_logger  # noqa: PLC0415

    _log = get_logger(__name__)

    _log.debug("social_login.start", api_key_set=bool(_settings.FIREBASE_WEB_API_KEY))

    if not _settings.FIREBASE_WEB_API_KEY:
        raise UnauthorizedError("Social login is not configured on this server.")

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={_settings.FIREBASE_WEB_API_KEY}",
            json={"idToken": payload.firebase_token},
        )

    _log.debug("social_login.lookup", status=resp.status_code, body=resp.text[:300])

    if resp.status_code != 200:
        raise UnauthorizedError("Firebase token verification failed.")

    users_list = resp.json().get("users", [])
    if not users_list:
        raise UnauthorizedError("Firebase token verification failed.")

    fb_user = users_list[0]
    email: str | None = fb_user.get("email")
    email_verified: bool = fb_user.get("emailVerified", False)

    if not email or not email_verified:
        raise UnauthorizedError("Firebase token does not contain a verified email.")

    name: str = fb_user.get("displayName") or email.split("@")[0]

    user = await get_or_create_social_user(db, email=email, name=name)

    # Ensure existing accounts created before social login are marked verified
    if not user.email_verified:
        user.email_verified = True

    await db.commit()
    return create_token_pair(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: LogoutRequest, current_user: CurrentUser) -> None:
    """Invalidate the current session.

    Revokes the supplied refresh token's ``jti`` in Redis so it cannot be
    used to obtain new tokens even if the client fails to discard it.
    The client must also discard both tokens locally.
    """
    try:
        token_data = decode_token(payload.refresh_token)
        jti: str | None = token_data.get("jti")
        if jti:
            exp = token_data.get("exp", 0)
            remaining_ttl = max(1, int(exp - datetime.now(UTC).timestamp()))
            revoke_jti(jti, remaining_ttl)
    except Exception:  # noqa: BLE001
        # Token may already be expired — logout succeeds regardless
        pass
    return None


@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def me(current_user: CurrentUser) -> UserResponse:
    """Return the profile of the currently authenticated user."""
    return UserResponse.model_validate(current_user)
