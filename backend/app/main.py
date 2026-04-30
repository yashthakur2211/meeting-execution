"""FastAPI application factory and entry point."""

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware

from app.config.settings import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestIDMiddleware, configure_logging


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add hardened HTTP security headers to every response."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        # HSTS: enforce HTTPS for 1 year; only set over HTTPS to avoid breaking local dev
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "connect-src 'self' https://*.googleapis.com https://*.firebaseapp.com; "
            "frame-src 'none'; "
            "object-src 'none'; "
            "base-uri 'self'"
        )
        return response


# ── Application factory ────────────────────────────────────────────────────────


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    configure_logging()

    limiter = Limiter(key_func=get_remote_address)

    app = FastAPI(
        title="Meeting Execution Platform",
        description=(
            "Automatically extract action items from meetings, assign owners, "
            "send personalised task emails, and track execution."
        ),
        version="0.1.0",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
    )

    # ── Rate limiting ──────────────────────────────────────────────────────
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # ── Middleware ─────────────────────────────────────────────────────────
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestIDMiddleware)

    allowed_origins = [
        settings.FRONTEND_URL,
        "http://localhost:5173",
        "http://localhost:3000",
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # ── Exception handlers ─────────────────────────────────────────────────
    register_exception_handlers(app)

    # ── Routers ────────────────────────────────────────────────────────────
    from app.modules.auth.router import router as auth_router  # noqa: PLC0415
    from app.modules.users.router import router as users_router  # noqa: PLC0415

    app.include_router(auth_router)
    app.include_router(users_router)

    from app.modules.meetings.router import router as meetings_router  # noqa: PLC0415

    app.include_router(meetings_router)

    from app.modules.transcripts.router import (  # noqa: PLC0415
        router as transcripts_router,
    )

    app.include_router(transcripts_router)

    from app.modules.tasks.router import router as tasks_router  # noqa: PLC0415

    app.include_router(tasks_router)

    from app.modules.speakers.router import router as speakers_router  # noqa: PLC0415

    app.include_router(speakers_router)

<<<<<<< HEAD
    from app.modules.calendar.router import router as calendar_router  # noqa: PLC0415

    app.include_router(calendar_router)

    from app.modules.subscription.router import router as subscription_router  # noqa: PLC0415
    app.include_router(subscription_router)

=======
>>>>>>> 5fd675c45c08beec6f72ed8326bc851513e11cc6
    # Modules to add in later phases:
    #   Phase 7: email dispatch
    #   Phase 12: summaries

    # ── Health check ───────────────────────────────────────────────────────
    @app.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        """Liveness probe — returns 200 when the app is running."""
        return {"status": "ok", "version": "0.1.0"}

    return app


# ── Module-level app instance (used by uvicorn) ────────────────────────────────
app = create_app()
