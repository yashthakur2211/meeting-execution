"""Async SQLAlchemy engine, session factory, and FastAPI dependency."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config.settings import settings


# ── SSL connect args (required for Azure Database for PostgreSQL) ───────────────
def _connect_args() -> dict:
    """Return asyncpg connect_args with SSL when connecting to Azure PostgreSQL.

    Azure Database for PostgreSQL Flexible Server enforces SSL by default.
    Detected by DB_HOST being set (Azure) or 'azure.com' in the URL.
    """
    url = str(settings.safe_database_url)
    if settings.DB_HOST or "azure.com" in url or "ssl=require" in url:
        return {"ssl": "require"}
    return {}


# ── Engine ─────────────────────────────────────────────────────────────────────
_db_url = settings.safe_database_url
_is_sqlite = str(_db_url).startswith("sqlite")
_engine_kwargs: dict = {"echo": not settings.is_production}
if _is_sqlite:
    from sqlalchemy.pool import StaticPool  # noqa: PLC0415

    _engine_kwargs["poolclass"] = StaticPool
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs["pool_pre_ping"] = True
    _engine_kwargs["pool_size"] = 10
    _engine_kwargs["max_overflow"] = 20
    _engine_kwargs["connect_args"] = _connect_args()

engine = create_async_engine(_db_url, **_engine_kwargs)

# ── Session factory ────────────────────────────────────────────────────────────
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # avoid lazy-load errors after commit
    autoflush=False,
    autocommit=False,
)


# ── Declarative base ───────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    """All ORM models inherit from this base."""

    pass


# ── FastAPI dependency ─────────────────────────────────────────────────────────
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an ``AsyncSession`` and guarantee it is closed afterwards.

    Usage::

        @router.get("/example")
        async def example(db: AsyncSession = Depends(get_db)) -> dict:
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
