"""Shared pytest fixtures for the entire test suite."""

import asyncio
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (AsyncSession, async_sessionmaker,
                                    create_async_engine)

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import create_app
from app.modules.attendance.models import Attendance  # noqa: F401
# ── Model imports ensure SQLite test DB creates all tables ────────────────────
from app.modules.auth.models import User  # noqa: F401
from app.modules.meetings.models import Meeting  # noqa: F401
from app.modules.recordings.models import Recording  # noqa: F401
from app.modules.speakers.models import SpeakerMapping  # noqa: F401
from app.modules.summaries.models import (MeetingSummary,  # noqa: F401
                                          SummaryShare)
from app.modules.tasks.models import (SecureTaskToken, Task,  # noqa: F401
                                      TaskUpdate)
from app.modules.transcripts.models import TranscriptSegment  # noqa: F401

# ── In-memory SQLite for tests (no Postgres needed) ───────────────────────────
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


# ── Event loop (module-scoped so fixtures can share it) ───────────────────────
@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ── Database setup / teardown ─────────────────────────────────────────────────
@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_database():
    """Create all tables once per session; drop them after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield a test AsyncSession that is rolled back after each test."""
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


# ── FastAPI test app ───────────────────────────────────────────────────────────
@pytest.fixture(scope="session")
def app() -> FastAPI:
    return create_app()


@pytest_asyncio.fixture
async def client(
    app: FastAPI, db_session: AsyncSession
) -> AsyncGenerator[AsyncClient, None]:
    """Return an AsyncClient wired to the test database session."""

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


# ── Reusable user factories ────────────────────────────────────────────────────
@pytest_asyncio.fixture
async def sample_user(db_session: AsyncSession) -> User:
    """Insert and return a plain MEMBER user."""
    user = User(
        name="Test User",
        email="test@example.com",
        hashed_password=hash_password("password123"),
        role="member",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def organizer_user(db_session: AsyncSession) -> User:
    """Insert and return an ORGANIZER user."""
    user = User(
        name="Organizer",
        email="organizer@example.com",
        hashed_password=hash_password("password123"),
        role="organizer",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def auth_headers(client: AsyncClient) -> dict[str, str]:
    """Register a fresh user and return Bearer headers."""
    resp = await client.post(
        "/auth/register",
        json={
            "name": "Auth User",
            "email": "authuser@example.com",
            "password": "securepass",
        },
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def organizer_headers(
    client: AsyncClient, db_session: AsyncSession
) -> dict[str, str]:
    """Register a user, manually elevate to organizer, return Bearer headers."""
    resp = await client.post(
        "/auth/register",
        json={"name": "Org User", "email": "org@example.com", "password": "securepass"},
    )
    assert resp.status_code == 201
    data = resp.json()
    # Elevate role directly in DB
    from sqlalchemy import update  # noqa: PLC0415

    await db_session.execute(
        update(User).where(User.email == "org@example.com").values(role="organizer")
    )
    await db_session.flush()
    return {"Authorization": f"Bearer {data['access_token']}"}
