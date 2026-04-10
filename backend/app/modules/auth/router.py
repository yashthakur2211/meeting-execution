"""Auth endpoints — register, login, refresh, logout, me."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.security import decode_token
from app.modules.auth.dependencies import CurrentUser
from app.modules.auth.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.modules.auth.service import (
    authenticate_user,
    create_token_pair,
    get_user_by_id,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])
DbDep = Annotated[AsyncSession, Depends(get_db)]

_limiter = Limiter(key_func=get_remote_address)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@_limiter.limit("10/minute")
async def register(request: Request, payload: RegisterRequest, db: DbDep) -> TokenResponse:
    """Create a new account and return a token pair."""
    user = await register_user(db, payload)
    return create_token_pair(user)


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
@_limiter.limit("10/minute")
async def login(request: Request, payload: LoginRequest, db: DbDep) -> TokenResponse:
    """Authenticate with email + password and return a token pair."""
    user = await authenticate_user(db, payload.email, payload.password)
    return create_token_pair(user)


@router.post("/refresh", response_model=TokenResponse, status_code=status.HTTP_200_OK)
@_limiter.limit("30/minute")
async def refresh(request: Request, payload: RefreshRequest, db: DbDep) -> TokenResponse:
    """Exchange a valid refresh token for a new access + refresh token pair (rotation)."""
    token_data = decode_token(payload.refresh_token)

    if token_data.get("type") != "refresh":
        raise UnauthorizedError("Provided token is not a refresh token.")

    import uuid  # noqa: PLC0415

    try:
        user_id = uuid.UUID(token_data["sub"])
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid token payload.") from exc

    user = await get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive.")

    return create_token_pair(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(current_user: CurrentUser) -> None:
    """Invalidate the current session.

    The client must discard its tokens on receipt of this response.
    Server-side refresh token revocation can be added here once a
    Redis token store is implemented.
    """
    # Client is responsible for clearing stored tokens.
    # Future: delete refresh token from Redis store here.
    return None


@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def me(current_user: CurrentUser) -> UserResponse:
    """Return the profile of the currently authenticated user."""
    return UserResponse.model_validate(current_user)
