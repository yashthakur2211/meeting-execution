"""Celery pipeline orchestrator.

Chains the AI processing steps in order:
    transcribe_audio → extract_tasks → generate_summary → finalize_processing

Each task in the chain:
- Receives meeting_id as its argument
- Updates meetings.status to reflect progress
- Returns meeting_id so the next task in the chain receives it
- On failure, calls handle_pipeline_failure which sets status = PROCESSING_FAILED

Usage::

    from app.workflows.processing_pipeline import start_processing_pipeline
    start_processing_pipeline(meeting_id)
"""

import redis as redis_lib

from celery import chain, signature

from app.config.settings import settings
from app.core.celery_app import celery_app
from app.core.logging import get_logger

log = get_logger(__name__)

# Redis key pattern: pipeline_task:{meeting_id} → Celery task ID
# TTL matches the maximum expected pipeline duration (24 h).
_PIPELINE_KEY_TTL = 86_400


def _pipeline_redis_key(meeting_id: str) -> str:
    return f"pipeline_task:{meeting_id}"


def start_processing_pipeline(meeting_id: str) -> None:
    """Enqueue the full AI pipeline for *meeting_id*.

    This is called synchronously from the upload endpoint and returns
    immediately — all work happens in Celery workers.

    Pipeline steps (all in the ``pipeline`` queue):
        1. transcribe_audio   — Azure STT + diarization
        2. extract_tasks      — Azure OpenAI GPT-4o
        3. generate_summary   — Azure OpenAI summary
        4. finalize_processing — set status = NEEDS_REVIEW

    On any step failure, ``handle_pipeline_failure`` is triggered.
    """
    log.info("pipeline.enqueue", meeting_id=meeting_id)

    pipeline = chain(
        signature("app.jobs.transcription_tasks.transcribe_audio", args=[meeting_id]),
        signature("app.jobs.extraction_tasks.extract_tasks"),
        signature("app.jobs.summary_tasks.generate_summary"),
        signature("app.jobs.extraction_tasks.finalize_processing"),
    ).on_error(
        signature("app.jobs.transcription_tasks.handle_pipeline_failure")
    )

    result = pipeline.delay()

    # Store the root task ID so the cancel endpoint can revoke it.
    r = redis_lib.from_url(settings.REDIS_URL, decode_responses=True)
    r.setex(_pipeline_redis_key(meeting_id), _PIPELINE_KEY_TTL, result.id)
    log.info("pipeline.task_stored", meeting_id=meeting_id, task_id=result.id)


def start_extraction_pipeline(meeting_id: str) -> None:
    """Enqueue the extraction pipeline for *meeting_id*, skipping transcription.

    Used when the organiser uploads a pre-made transcript file.  Segments are
    already saved to the DB before this is called; we jump straight to GPT-4o
    task extraction.

    Pipeline steps (all in the ``pipeline`` queue):
        1. extract_tasks      — Azure OpenAI GPT-4o
        2. generate_summary   — Azure OpenAI summary
        3. finalize_processing — set status = NEEDS_REVIEW

    On any step failure, ``handle_pipeline_failure`` is triggered.
    """
    log.info("pipeline.extraction_enqueue", meeting_id=meeting_id)

    pipeline = chain(
        signature("app.jobs.extraction_tasks.extract_tasks", args=[meeting_id]),
        signature("app.jobs.summary_tasks.generate_summary"),
        signature("app.jobs.extraction_tasks.finalize_processing"),
    ).on_error(
        signature("app.jobs.transcription_tasks.handle_pipeline_failure")
    )

    result = pipeline.delay()

    r = redis_lib.from_url(settings.REDIS_URL, decode_responses=True)
    r.setex(_pipeline_redis_key(meeting_id), _PIPELINE_KEY_TTL, result.id)
    log.info("pipeline.extraction_task_stored", meeting_id=meeting_id, task_id=result.id)
