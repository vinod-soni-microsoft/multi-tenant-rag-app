"""Azure Blob Storage service – uses async SDK with Managed Identity."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from azure.identity.aio import DefaultAzureCredential
from azure.storage.blob import ContentSettings
from azure.storage.blob.aio import BlobServiceClient, ContainerClient

from app.config import settings

logger = logging.getLogger(__name__)


class BlobStorageService:
    """Handles per-user blob storage under ``{container}/{user_id}/``."""

    def __init__(self) -> None:
        # Exclude IMDS credential in local dev to avoid long timeouts
        if settings.APP_ENV == "development":
            self._credential = DefaultAzureCredential(
                exclude_managed_identity_credential=True,
            )
        else:
            self._credential = DefaultAzureCredential()
        self._blob_service = BlobServiceClient(
            account_url=settings.AZURE_STORAGE_ACCOUNT_URL,
            credential=self._credential,
        )
        self._container_name = settings.AZURE_STORAGE_CONTAINER_NAME

    # ── helpers ───────────────────────────────────────────────────────
    def _container(self) -> ContainerClient:
        return self._blob_service.get_container_client(self._container_name)

    @staticmethod
    def _blob_path(user_id: str, filename: str) -> str:
        """Prefix every blob with the user-id to provide storage-level isolation."""
        return f"{user_id}/{filename}"

    # ── public API ────────────────────────────────────────────────────
    async def upload_blob(
        self, user_id: str, filename: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        """Upload *data* and return the full blob path."""
        blob_path = self._blob_path(user_id, filename)
        container = self._container()
        blob_client = container.get_blob_client(blob_path)
        await blob_client.upload_blob(
            data, overwrite=True, content_settings=ContentSettings(content_type=content_type)
        )
        logger.info("Uploaded blob %s (%d bytes)", blob_path, len(data))
        return blob_path

    async def download_blob(self, user_id: str, filename: str) -> bytes:
        blob_path = self._blob_path(user_id, filename)
        container = self._container()
        blob_client = container.get_blob_client(blob_path)
        stream = await blob_client.download_blob()
        return await stream.readall()

    async def list_user_blobs(self, user_id: str) -> List[Dict[str, Any]]:
        """Return metadata dicts for blobs belonging to *user_id*."""
        container = self._container()
        prefix = f"{user_id}/"
        blobs: List[Dict[str, Any]] = []
        async for blob in container.list_blobs(name_starts_with=prefix):
            blobs.append({
                "filename": blob.name.removeprefix(prefix),
                "size_bytes": blob.size,
                "content_type": (blob.content_settings.content_type
                                  if blob.content_settings else "application/octet-stream"),
                "uploaded_at": blob.last_modified.isoformat() if blob.last_modified else None,
            })
        return blobs

    async def delete_blob(self, user_id: str, filename: str) -> None:
        blob_path = self._blob_path(user_id, filename)
        container = self._container()
        blob_client = container.get_blob_client(blob_path)
        await blob_client.delete_blob()
        logger.info("Deleted blob %s", blob_path)

    async def close(self) -> None:
        await self._blob_service.close()
        await self._credential.close()