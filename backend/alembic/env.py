"""Alembic environment configuration with async SQLAlchemy support."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

# Import Base so Alembic can discover all ORM models for autogenerate
from app.core.database import Base, _connect_args  # noqa: F401
from app.config.settings import settings

# Import all models here so Alembic autogenerate can detect them.
from app.modules.auth.models import User  # noqa: F401  Phase 2
from app.modules.meetings.models import Meeting  # noqa: F401  Phase 3
from app.modules.recordings.models import Recording  # noqa: F401  Phase 3
from app.modules.attendance.models import Attendance  # noqa: F401  Phase 3
from app.modules.transcripts.models import TranscriptSegment  # noqa: F401  Phase 4
from app.modules.speakers.models import SpeakerMapping  # noqa: F401  Phase 4
from app.modules.tasks.models import Task, TaskUpdate, SecureTaskToken  # noqa: F401  Phase 5
from app.modules.summaries.models import MeetingSummary, SummaryShare  # noqa: F401  Phase 5
<<<<<<< HEAD
from app.modules.calendar.models import ConnectedAccount, CalendarEvent, CalendarParticipant  # noqa: F401  Calendar integration
from app.modules.subscription.models import Plan, Subscription, UsageRecord, RateLimitWindow, UpgradeEvent  # noqa: F401  Subscription system
=======
>>>>>>> 5fd675c45c08beec6f72ed8326bc851513e11cc6

config = context.config
config.set_main_option("sqlalchemy.url", str(settings.safe_database_url))

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (no live DB connection needed)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):  # type: ignore[no-untyped-def]
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Run migrations in 'online' mode using an async engine."""
    connectable = create_async_engine(
        settings.safe_database_url,
        connect_args=_connect_args(),
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
