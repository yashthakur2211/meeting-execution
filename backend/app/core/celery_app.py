"""Celery application configuration.

Three queues:
- ``pipeline`` — CPU/IO-heavy AI tasks (transcription, extraction, summary)
- ``email``    — outbound email dispatch and reminders
- ``celery``   — lightweight scheduled / housekeeping tasks

Workers are started with::

    celery -A app.core.celery_app worker -Q pipeline,email,celery --loglevel=info

Beat scheduler (runs once, triggers periodic tasks)::

    celery -A app.core.celery_app beat --loglevel=info
"""

import ssl

from celery import Celery
from celery.schedules import crontab

from app.config.constants import QUEUE_DEFAULT, QUEUE_EMAIL, QUEUE_PIPELINE
from app.config.settings import settings

celery_app = Celery(
    "meeting_platform",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

# ── Azure Cache for Redis uses rediss:// (SSL on port 6380) ────────────────────
# redis-py / Celery handle the SSL handshake automatically with the rediss://
# scheme, but we disable hostname verification to avoid certificate CN mismatches
# on Azure's wildcard cert (*.redis.cache.windows.net).
_redis_ssl_opts: dict = {}
if settings.celery_broker_url.startswith("rediss://"):
    _redis_ssl_opts = {"ssl_cert_reqs": ssl.CERT_NONE}

celery_app.conf.update(
    # Serialization
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    # Timezone
    timezone="UTC",
    enable_utc=True,
    # Reliability
    task_acks_late=True,            # ack only after task succeeds (prevents data loss on crash)
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,   # one task at a time per worker slot (fair dispatch)
    # Results
    result_expires=86_400,          # keep results for 24 h
    # SSL (Azure Cache for Redis — only populated when using rediss://)
    broker_use_ssl=_redis_ssl_opts or None,
    redis_backend_use_ssl=_redis_ssl_opts or None,
    # Routing
    task_routes={
        "app.jobs.transcription_tasks.*": {"queue": QUEUE_PIPELINE},
        "app.jobs.extraction_tasks.*": {"queue": QUEUE_PIPELINE},
        "app.jobs.summary_tasks.*": {"queue": QUEUE_PIPELINE},
        "app.jobs.email_tasks.*": {"queue": QUEUE_EMAIL},
        "app.jobs.scheduled_tasks.*": {"queue": QUEUE_DEFAULT},
        "app.jobs.calendar_sync_tasks.*": {"queue": QUEUE_DEFAULT},
    },
    task_default_queue=QUEUE_DEFAULT,
    # ── Celery Beat periodic schedule ──────────────────────────────────────────
    beat_schedule={
        # Mark overdue tasks every day at 00:05 UTC
        "mark-overdue-tasks": {
            "task": "app.jobs.scheduled_tasks.mark_overdue_tasks",
            "schedule": crontab(hour=0, minute=5),
        },
        # Auto-proceed stalled speaker mapping every 6 hours
        "auto-proceed-speaker-mapping": {
            "task": "app.jobs.scheduled_tasks.auto_proceed_speaker_mapping",
            "schedule": crontab(minute=0, hour="*/6"),
        },
        # Auto-complete meetings with all tasks closed, daily at 00:15 UTC
        "auto-complete-meetings": {
            "task": "app.jobs.scheduled_tasks.auto_complete_meetings",
            "schedule": crontab(hour=0, minute=15),
        },
        # Reminder emails 3 days before due date — daily at 08:00 UTC
        "send-reminders-3-days": {
            "task": "app.jobs.email_tasks.send_reminder_emails",
            "schedule": crontab(hour=8, minute=0),
            "kwargs": {"days_before": 3},
        },
        # Reminder emails 1 day before due date — daily at 08:00 UTC
        "send-reminders-1-day": {
            "task": "app.jobs.email_tasks.send_reminder_emails",
            "schedule": crontab(hour=8, minute=0),
            "kwargs": {"days_before": 1},
        },
        # 'Did you follow up?' check-ins for overdue follow-up tasks — daily at 09:00 UTC
        "send-followup-reminders": {
            "task": "app.jobs.email_tasks.send_followup_reminders",
            "schedule": crontab(hour=9, minute=0),
        },
        # Halftime reminders for follow-up tasks — every 4 hours
        "send-followup-halftime-reminders": {
            "task": "app.jobs.email_tasks.send_followup_halftime_reminders",
            "schedule": crontab(minute=0, hour="*/4"),
        },
        # Escalate overdue follow-ups to organizer — daily at 10:00 UTC
        "escalate-overdue-followups": {
            "task": "app.jobs.email_tasks.escalate_overdue_followups",
            "schedule": crontab(hour=10, minute=0),
        },
        # Purge expired / revoked tokens — weekly on Monday at 03:00 UTC
        "cleanup-expired-tokens": {
            "task": "app.jobs.scheduled_tasks.cleanup_expired_tokens",
            "schedule": crontab(hour=3, minute=0, day_of_week=1),
        },
        # Sync all user calendars — every 10 minutes
        "sync-all-calendars": {
            "task": "app.jobs.calendar_sync_tasks.sync_all_calendars_beat",
            "schedule": crontab(minute="*/10"),
        },
    },
)

# Register task modules so Celery discovers @celery_app.task decorators.
celery_app.autodiscover_tasks(
    [
        "app.jobs.transcription_tasks",   # Phase 4
        "app.jobs.extraction_tasks",      # Phase 5
        "app.jobs.summary_tasks",         # Phase 5
        "app.jobs.email_tasks",           # Phase 7
        "app.jobs.scheduled_tasks",       # Phase 8
        "app.jobs.calendar_sync_tasks",   # Calendar integration
    ],
    force=True,
)
