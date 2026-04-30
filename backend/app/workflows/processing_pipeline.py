"""Pipeline trigger — delegates to Azure Durable Functions via HTTP.

Replaces the old Celery chain approach.  FastAPI calls these functions from
upload endpoints; they fire-and-forget an HTTP request to the Functions app
which orchestrates the full async pipeline.

The Functions app URL is configured via AZURE_FUNCTIONS_BASE_URL in settings.
"""

import httpx

from app.config.settings import settings
from app.core.logging import get_logger

log = get_logger(__name__)


def _base_url() -> str:
    return settings.AZURE_FUNCTIONS_BASE_URL.rstrip("/")


def _headers() -> dict:
    """Auth header for the Functions app (empty in local dev)."""
    if settings.AZURE_FUNCTIONS_KEY:
        return {"x-functions-key": settings.AZURE_FUNCTIONS_KEY}
    return {}


def is_local_dev() -> bool:
    """True when Azure Functions URL points to localhost — pipeline is not running."""
    url = _base_url().lower()
    return "localhost" in url or "127.0.0.1" in url


async def start_processing_pipeline(meeting_id: str) -> None:
    """Trigger the full pipeline: transcribe → extract → summarize → finalize."""
    if is_local_dev():
        log.warning("pipeline.skipped_local_dev", meeting_id=meeting_id,
                    reason="AZURE_FUNCTIONS_BASE_URL points to localhost — deploy Azure Functions to enable processing")
        return
    url = f"{_base_url()}/api/start/full/{meeting_id}"
    log.info("pipeline.trigger", meeting_id=meeting_id, url=url)
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, headers=_headers())
        if resp.status_code not in (200, 202):
            resp.raise_for_status()
    log.info("pipeline.triggered", meeting_id=meeting_id)


async def start_extraction_pipeline(meeting_id: str) -> None:
    """Trigger extraction-only pipeline: extract → summarize → finalize.

    Used when the organiser uploads a pre-made transcript file — transcription
    is already done, segments are in the DB.
    """
    if is_local_dev():
        log.warning("pipeline.skipped_local_dev", meeting_id=meeting_id,
                    reason="AZURE_FUNCTIONS_BASE_URL points to localhost — deploy Azure Functions to enable processing")
        return
    url = f"{_base_url()}/api/start/extraction/{meeting_id}"
    log.info("pipeline.extraction_trigger", meeting_id=meeting_id, url=url)
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, headers=_headers())
        if resp.status_code not in (200, 202):
            resp.raise_for_status()
    log.info("pipeline.extraction_triggered", meeting_id=meeting_id)


async def terminate_pipeline(meeting_id: str) -> None:
    """Terminate a running pipeline orchestration (used by the cancel endpoint)."""
    if is_local_dev():
        log.warning("pipeline.terminate_skipped_local_dev", meeting_id=meeting_id)
        return
    url = f"{_base_url()}/api/terminate/{meeting_id}"
    log.info("pipeline.terminate", meeting_id=meeting_id)
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(url, headers=_headers())
        # 404 means no orchestration was running — that's fine
        if resp.status_code not in (200, 404):
            resp.raise_for_status()
    log.info("pipeline.terminated", meeting_id=meeting_id)
