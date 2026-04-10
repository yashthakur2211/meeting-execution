"""FastAPI application factory and entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.config.settings import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestIDMiddleware, configure_logging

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
        allow_methods=["*"],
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

    from app.modules.transcripts.router import router as transcripts_router  # noqa: PLC0415
    app.include_router(transcripts_router)

    from app.modules.tasks.router import router as tasks_router  # noqa: PLC0415
    app.include_router(tasks_router)

    from app.modules.speakers.router import router as speakers_router  # noqa: PLC0415
    app.include_router(speakers_router)

    # Modules to add in later phases:
    #   Phase 7: email dispatch
    #   Phase 12: summaries

    return app


# ── Module-level app instance (used by uvicorn) ────────────────────────────────
app = create_app()


# ── Health check ───────────────────────────────────────────────────────────────

@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Liveness probe — returns 200 when the app is running."""
    return {"status": "ok", "version": "0.1.0"}
