"""Custom domain exceptions and their FastAPI HTTP exception handlers."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


# ── Base ───────────────────────────────────────────────────────────────────────


class AppError(Exception):
    """Base class for all application exceptions."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


# ── Domain exceptions ──────────────────────────────────────────────────────────


class NotFoundError(AppError):
    """Raised when a requested resource does not exist."""


class UnauthorizedError(AppError):
    """Raised when authentication is missing or invalid."""


class ForbiddenError(AppError):
    """Raised when the user lacks permission to perform the action."""


class ValidationError(AppError):
    """Raised when input data fails business-rule validation."""


class ProcessingError(AppError):
    """Raised when the AI pipeline or an external service fails."""


class ConflictError(AppError):
    """Raised when an operation would create a duplicate or conflicting state."""


# ── HTTP status mapping ────────────────────────────────────────────────────────

_STATUS_MAP: dict[type[AppError], int] = {
    NotFoundError: 404,
    UnauthorizedError: 401,
    ForbiddenError: 403,
    ValidationError: 422,
    ProcessingError: 500,
    ConflictError: 409,
}


def _make_handler(exc_class: type[AppError]):  # type: ignore[return]
    """Factory that returns a FastAPI exception handler for *exc_class*."""
    status_code = _STATUS_MAP[exc_class]

    async def handler(request: Request, exc: AppError) -> JSONResponse:  # noqa: ARG001
        return JSONResponse(
            status_code=status_code,
            content={"error": exc.message, "code": exc_class.__name__},
        )

    return handler


# ── Registration helper ────────────────────────────────────────────────────────


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all domain exception handlers to *app*.

    Call this once inside ``create_app()`` or at module level in ``main.py``.
    """
    for exc_class in _STATUS_MAP:
        app.add_exception_handler(exc_class, _make_handler(exc_class))  # type: ignore[arg-type]
