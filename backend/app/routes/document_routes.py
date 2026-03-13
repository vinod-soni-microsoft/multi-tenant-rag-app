"""Document management routes – list & delete user documents."""

from __future__ import annotations

import asyncio
import logging

from quart import Blueprint, jsonify

from app.auth.decorators import token_required
from app.auth.user_context import get_current_user
from app.services.blob_storage_service import BlobStorageService
from app.services.search_indexing_service import SearchIndexingService

logger = logging.getLogger(__name__)

# Fail fast if Azure is unreachable instead of hanging for 20+ seconds
_AZURE_TIMEOUT = 10  # seconds

document_bp = Blueprint("documents", __name__)


@document_bp.route("/documents", methods=["GET"])
@token_required
async def list_documents():
    """Return a list of documents uploaded by the authenticated user."""
    user = get_current_user()
    blob_svc = BlobStorageService()
    try:
        async with asyncio.timeout(_AZURE_TIMEOUT):
            blobs = await blob_svc.list_user_blobs(user.user_id)
    except (TimeoutError, Exception) as exc:
        logger.warning("Failed to list documents for user=%s: %s", user.user_id, exc)
        await blob_svc.close()
        return jsonify({"error": "Azure Storage is temporarily unreachable. Please try again shortly."}), 503
    finally:
        await blob_svc.close()

    documents = []
    for blob in blobs:
        documents.append({
            "id": blob["filename"],
            "user_id": user.user_id,
            "filename": blob["filename"],
            "content_type": blob.get("content_type", "application/octet-stream"),
            "blob_url": "",
            "size_bytes": blob.get("size_bytes", 0),
            "uploaded_at": blob.get("uploaded_at", ""),
            "chunk_count": 0,
            "status": "indexed",
        })

    return jsonify({"documents": documents}), 200


@document_bp.route("/documents/<filename>", methods=["DELETE"])
@token_required
async def delete_document(filename: str):
    """Delete a specific document and its search-index entries."""
    user = get_current_user()

    try:
        async with asyncio.timeout(_AZURE_TIMEOUT):
            # Delete blob
            blob_svc = BlobStorageService()
            try:
                await blob_svc.delete_blob(user.user_id, filename)
            except Exception:
                logger.exception("Error deleting blob %s for user %s", filename, user.user_id)
            finally:
                await blob_svc.close()

            # Delete search index entries
            indexer = SearchIndexingService()
            try:
                await indexer.delete_user_documents(user.user_id, document_id=filename)
            except Exception:
                logger.exception("Error deleting search index entries for %s", filename)
            finally:
                await indexer.close()
    except TimeoutError:
        logger.warning("Delete timed out for %s (user=%s) – Azure may be unreachable", filename, user.user_id)
        return jsonify({"error": "Azure is temporarily unreachable. Please try again shortly."}), 503

    logger.info("Deleted document %s for user=%s", filename, user.user_id)
    return jsonify({"message": f"Document '{filename}' deleted."}), 200