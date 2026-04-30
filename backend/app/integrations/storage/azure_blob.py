"""Azure Blob Storage integration for meeting recordings.

All uploads follow the naming convention:
    recordings/{meeting_id}/{uuid}_{original_filename}

This keeps blobs organised per-meeting and avoids name collisions.
"""

import re
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote

from azure.core.exceptions import AzureError
from azure.storage.blob import ContentSettings
from azure.storage.blob.aio import BlobServiceClient

from app.config.settings import settings
from app.core.exceptions import ProcessingError
from app.core.logging import get_logger

log = get_logger(__name__)


class AzureBlobStorage:
    """Async wrapper around Azure Blob Storage for recording uploads."""

    def __init__(self) -> None:
        self._client: BlobServiceClient | None = None

    def _get_client(self) -> BlobServiceClient:
        if self._client is None:
            self._client = BlobServiceClient.from_connection_string(
                settings.AZURE_STORAGE_CONNECTION_STRING
            )
        return self._client

    # ── Upload ─────────────────────────────────────────────────────────────────

    async def upload_file(
        self,
        file_bytes: bytes,
        meeting_id: str,
        original_filename: str,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Upload *file_bytes* to blob storage and return the blob URL.

        Args:
            file_bytes: Raw file content.
            meeting_id: Used as the blob path prefix.
            original_filename: Preserved in the blob name for human readability.
            content_type: MIME type stored as blob metadata.

        Returns:
            Full blob URL (without SAS — use ``generate_sas_url`` for time-limited links).

        Raises:
            ProcessingError: If the Azure upload fails.
        """
        blob_name = f"recordings/{meeting_id}/{uuid.uuid4()}_{original_filename}"
        log.info("blob.upload.start", blob_name=blob_name, size_bytes=len(file_bytes))

        try:
            client = self._get_client()
            container = client.get_container_client(settings.AZURE_STORAGE_CONTAINER)
            blob_client = container.get_blob_client(blob_name)

            await blob_client.upload_blob(
                file_bytes,
                overwrite=True,
                content_settings=ContentSettings(content_type=content_type),
            )

            blob_url = blob_client.url
            log.info("blob.upload.done", blob_name=blob_name, url=blob_url)
            return blob_url

        except AzureError as exc:
            log.error("blob.upload.failed", blob_name=blob_name, error=str(exc))
            raise ProcessingError(f"Failed to upload recording: {exc}") from exc

    # ── SAS URL ────────────────────────────────────────────────────────────────

    async def generate_sas_url(self, blob_url: str, expiry_hours: int = 24) -> str:
        """Return a time-limited SAS URL for *blob_url*.

        Args:
            blob_url: The permanent blob URL returned by ``upload_file``.
            expiry_hours: How long the SAS URL remains valid.

        Returns:
            SAS URL string valid for *expiry_hours* hours.

        Raises:
            ProcessingError: If SAS generation fails.
        """
        # Extract blob name from URL: everything after the container segment.
        # URL-decode because blob_client.url returns %-encoded names (e.g. %20 for space)
        # but generate_blob_sas expects the raw, decoded blob name.
        try:
            container = settings.AZURE_STORAGE_CONTAINER
            # URL pattern: https://<account>.blob.core.windows.net/<container>/<blob_name>
            blob_name = unquote(blob_url.split(f"/{container}/", 1)[1])
        except IndexError as exc:
            raise ProcessingError(
                f"Cannot parse blob name from URL: {blob_url}"
            ) from exc

        from azure.storage.blob import (BlobSasPermissions,  # noqa: PLC0415
                                        generate_blob_sas)

        try:
            client = self._get_client()
            account_name = client.account_name

            # Parse account key directly from the connection string — the async
            # BlobServiceClient credential object does not reliably expose account_key.
            conn_str = settings.AZURE_STORAGE_CONNECTION_STRING
            key_match = re.search(r"AccountKey=([^;]+)", conn_str)
            if not key_match:
                raise ProcessingError(
                    "AccountKey not found in AZURE_STORAGE_CONNECTION_STRING"
                )
            account_key = key_match.group(1).strip()

            sas_token = generate_blob_sas(
                account_name=account_name,
                container_name=container,
                blob_name=blob_name,
                account_key=account_key,
                permission=BlobSasPermissions(read=True),
                expiry=datetime.now(UTC) + timedelta(hours=expiry_hours),
            )
            sas_url = f"{blob_url}?{sas_token}"
            log.info(
                "blob.sas.generated",
                account_name=account_name,
                container=container,
                blob_name=blob_name,
                url_prefix=sas_url[:80],
            )
            return sas_url

        except AzureError as exc:
            log.error("blob.sas.failed", blob_name=blob_name, error=str(exc))
            raise ProcessingError(f"Failed to generate SAS URL: {exc}") from exc

    # ── Delete ─────────────────────────────────────────────────────────────────

    async def delete_blob(self, blob_url: str) -> None:
        """Delete the blob at *blob_url* (best-effort; logs but does not raise on 404)."""
        try:
            container = settings.AZURE_STORAGE_CONTAINER
            blob_name = blob_url.split(f"/{container}/", 1)[1]
            client = self._get_client()
            blob_client = client.get_container_client(container).get_blob_client(
                blob_name
            )
            await blob_client.delete_blob(delete_snapshots="include")
            log.info("blob.deleted", blob_name=blob_name)
        except AzureError as exc:
            log.warning("blob.delete.failed", blob_url=blob_url, error=str(exc))

    async def close(self) -> None:
        """Close the underlying async HTTP client."""
        if self._client:
            await self._client.close()
            self._client = None


# Module-level singleton
blob_storage = AzureBlobStorage()
