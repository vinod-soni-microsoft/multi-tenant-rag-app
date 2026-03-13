"""Azure AI Search indexing service – Managed Identity, user-scoped, guarded writes."""

from __future__ import annotations

import logging
from typing import Dict, List

from azure.identity.aio import DefaultAzureCredential
from azure.search.documents.aio import SearchClient

from app.config import settings
from app.models.chunk import Chunk

logger = logging.getLogger(__name__)

# Batch-upload limit recommended by Azure AI Search
_MAX_BATCH_SIZE = 1000


class SearchIndexingService:
    """Indexes document chunks into Azure AI Search with ``user_id`` field
    for strict per-user filtering.  Uses Managed Identity (no API keys).
    """

    def __init__(self) -> None:
        if settings.APP_ENV == "development":
            self._credential = DefaultAzureCredential(
                exclude_managed_identity_credential=True,
            )
        else:
            self._credential = DefaultAzureCredential()
        self._client = SearchClient(
            endpoint=settings.AZURE_SEARCH_ENDPOINT,
            index_name=settings.AZURE_SEARCH_INDEX_NAME,
            credential=self._credential,
        )

    # ── Public API ────────────────────────────────────────────────────

    async def index_chunks(self, chunks: List[Chunk]) -> int:
        """Upload *chunks* to the search index.  Returns number of docs indexed.

        Each chunk **must** carry a ``user_id`` to enable per-user filtering.
        Chunks are uploaded in batches of ``_MAX_BATCH_SIZE``.
        """
        if not chunks:
            return 0

        docs: List[Dict] = [
            {
                "id": c.id,
                "document_id": c.document_id,
                "user_id": c.user_id,
                "session_id": c.session_id,
                "content": c.content,
                "title": c.document_id,
                "chunk_index": c.chunk_index,
            }
            for c in chunks
        ]

        indexed = 0
        for i in range(0, len(docs), _MAX_BATCH_SIZE):
            batch = docs[i : i + _MAX_BATCH_SIZE]
            try:
                result = await self._client.upload_documents(documents=batch)
                succeeded = sum(1 for r in result if r.succeeded)
                indexed += succeeded
                logger.info(
                    "Indexed batch %d..%d  (%d/%d succeeded)",
                    i, i + len(batch), succeeded, len(batch),
                )
            except Exception:
                logger.exception("Failed to index batch %d..%d", i, i + len(batch))
                raise
        return indexed

    async def delete_user_documents(self, user_id: str, document_id: str) -> None:
        """Delete all chunks belonging to *user_id* for the given *document_id*."""
        # Search for all chunk IDs matching user + document
        filter_expr = f"user_id eq '{user_id}' and document_id eq '{document_id}'"
        chunk_ids: List[str] = []
        try:
            results = self._client.search(
                search_text="*",
                filter=filter_expr,
                select=["id"],
                top=1000,
            )
            async for result in results:
                chunk_ids.append(result["id"])
        except Exception:
            logger.exception("Error searching chunks for deletion: user=%s doc=%s", user_id, document_id)
            raise

        if not chunk_ids:
            logger.info("No indexed chunks found for user=%s doc=%s", user_id, document_id)
            return

        keys = [{"id": cid} for cid in chunk_ids]
        for i in range(0, len(keys), _MAX_BATCH_SIZE):
            batch = keys[i : i + _MAX_BATCH_SIZE]
            try:
                await self._client.delete_documents(documents=batch)
                logger.info("Deleted %d chunks for user=%s doc=%s", len(batch), user_id, document_id)
            except Exception:
                logger.exception("Error deleting chunks for user %s", user_id)
                raise

    async def close(self) -> None:
        await self._client.close()
        await self._credential.close()
