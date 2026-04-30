"""Azure Speech-to-Text client with speaker diarization.

Uses the Azure Batch Transcription REST API for files > 5 minutes
(recommended for production) and polls until the job completes.
This avoids blocking a Celery worker thread for the full duration.

For short files (≤ 5 min) a direct real-time SDK call is also available
via ``transcribe_short_file()``.

Azure Batch Transcription docs:
  https://learn.microsoft.com/azure/ai-services/speech-service/batch-transcription
"""

import asyncio
import time

import httpx

from app.config.constants import BATCH_TRANSCRIPTION_POLL_SECONDS
from app.config.settings import settings
from app.core.exceptions import ProcessingError
from app.core.logging import get_logger
from app.integrations.azure_speech.diarization import parse_diarization_result
from app.integrations.azure_speech.schemas import TranscriptionResult

log = get_logger(__name__)

_BATCH_API_VERSION = "2024-05-15-preview"


class AzureSpeechClient:
    """Async client for Azure Cognitive Services Speech-to-Text.

    Uses Batch Transcription for all uploads — this allows the Celery worker
    to submit the job and then poll, freeing the thread between checks.
    """

    def __init__(self) -> None:
        self._base_url = (
            f"https://{settings.AZURE_SPEECH_REGION}.api.cognitive.microsoft.com"
            f"/speechtotext/v3.2"
        )
        self._headers = {
            "Ocp-Apim-Subscription-Key": settings.AZURE_SPEECH_KEY,
            "Content-Type": "application/json",
        }

    # ── Public API ─────────────────────────────────────────────────────────────

    async def transcribe_with_diarization(
        self,
        blob_url: str,
        language: str = "en-US",
        max_speakers: int = 10,
    ) -> TranscriptionResult:
        """Submit a batch transcription job and wait for completion.

        Args:
            blob_url: Azure Blob Storage URL of the recording.
                      Must be accessible by the Speech service
                      (use a SAS URL or grant the service identity access).
            language: BCP-47 language tag (default: ``en-US``).
            max_speakers: Maximum number of speakers for diarization (1–36).

        Returns:
            ``TranscriptionResult`` with diarized segments.

        Raises:
            ProcessingError: On API errors or job failure.
        """
        async with httpx.AsyncClient(headers=self._headers, timeout=30.0) as http:
            job_url = await self._submit_batch_job(
                http, blob_url, language, max_speakers
            )
            log.info("speech.batch.submitted", job_url=job_url)

            result_url = await self._poll_until_done(http, job_url)
            log.info("speech.batch.done", result_url=result_url)

            raw_results = await self._fetch_results(http, result_url)

        return parse_diarization_result(raw_results)

    # ── Internal helpers ───────────────────────────────────────────────────────

    async def _submit_batch_job(
        self,
        http: httpx.AsyncClient,
        blob_url: str,
        language: str,
        max_speakers: int,
    ) -> str:
        """Submit batch transcription and return the job status URL."""
        payload = {
            "contentUrls": [blob_url],
            "locale": language,
            "displayName": f"meeting-{int(time.time())}",
            "properties": {
                "diarizationEnabled": True,
                "wordLevelTimestampsEnabled": False,
                "punctuationMode": "DictatedAndAutomatic",
                "profanityFilterMode": "None",
                "diarization": {"speakers": {"minCount": 1, "maxCount": max_speakers}},
            },
        }
        resp = await http.post(f"{self._base_url}/transcriptions", json=payload)
        if resp.status_code not in (200, 201):
            raise ProcessingError(
                f"Failed to submit batch transcription: {resp.status_code} {resp.text}"
            )
        return resp.json()["self"]

    async def _poll_until_done(
        self,
        http: httpx.AsyncClient,
        job_url: str,
        timeout_seconds: int = 3600,
    ) -> str:
        """Poll the batch job until it reaches a terminal state.

        Returns:
            URL of the transcription result files list.

        Raises:
            ProcessingError: If the job fails or times out.
        """
        deadline = time.monotonic() + timeout_seconds

        while time.monotonic() < deadline:
            resp = await http.get(job_url)
            if resp.status_code != 200:
                raise ProcessingError(f"Failed to poll batch job: {resp.status_code}")

            data = resp.json()
            job_status = data.get("status", "")

            if job_status == "Succeeded":
                return data["links"]["files"]
            if job_status == "Failed":
                error = data.get("properties", {}).get("error", {})
                raise ProcessingError(f"Batch transcription failed: {error}")

            log.debug("speech.batch.polling", status=job_status)
            await asyncio.sleep(BATCH_TRANSCRIPTION_POLL_SECONDS)

        raise ProcessingError("Batch transcription timed out after 1 hour.")

    async def _fetch_results(
        self,
        http: httpx.AsyncClient,
        files_url: str,
    ) -> list[dict]:
        """Download and flatten all transcription result files into raw segment dicts."""
        resp = await http.get(files_url)
        if resp.status_code != 200:
            raise ProcessingError(
                f"Failed to fetch result files list: {resp.status_code}"
            )

        files = resp.json().get("values", [])
        raw_segments: list[dict] = []

        for f in files:
            if f.get("kind") != "Transcription":
                continue
            content_url = f["links"]["contentUrl"]
            content_resp = await http.get(content_url)
            if content_resp.status_code != 200:
                log.warning("speech.result.fetch_failed", url=content_url)
                continue

            content = content_resp.json()
            # Batch API returns: {"combinedRecognizedPhrases": [...], "recognizedPhrases": [...]}
            for phrase in content.get("recognizedPhrases", []):
                raw_segments.append(
                    {
                        "speaker_id": phrase.get("speaker", "Unknown"),
                        "text": phrase.get("nBest", [{}])[0].get("display", ""),
                        "offset": phrase.get("offsetInTicks", 0),
                        "duration": phrase.get("durationInTicks", 0),
                    }
                )

        return raw_segments


# Module-level singleton
azure_speech_client = AzureSpeechClient()
