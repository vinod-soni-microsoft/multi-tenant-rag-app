"""Upload route – accepts a file, stores in Blob Storage, extracts text,
chunks with overlap, indexes into Azure AI Search (per-user scoped).

The full pipeline is:
  multipart file → Blob Storage → text extraction → chunking → index
"""

from __future__ import annotations

import asyncio
import logging

from quart import Blueprint, current_app, jsonify, request

from app.auth.decorators import token_required
from app.auth.user_context import get_current_user
from app.models.document import DocumentUploadResponse
from app.services.blob_storage_service import BlobStorageService
from app.services.chunking_service import ChunkingService
from app.services.document_extraction_service import DocumentExtractionService
from app.services.search_indexing_service import SearchIndexingService

logger = logging.getLogger(__name__)

upload_bp = Blueprint("upload", __name__)


@upload_bp.route("/upload", methods=["POST"])
@token_required
async def upload_file():
    """Upload & process a document for the authenticated user."""
    user = get_current_user()
    files = await request.files
    file = files.get("file")

    if file is None:
        return jsonify({"error": "No file provided"}), 400

    filename: str = file.filename or "untitled"
    content_type: str = file.content_type or "application/octet-stream"
    file_bytes: bytes = file.read()

    if not file_bytes:
        return jsonify({"error": "Empty file"}), 400

    try:
        async with asyncio.timeout(60):  # generous timeout for full upload pipeline
            # ---- 1. Upload to Blob Storage ----
            blob_svc = BlobStorageService()
            try:
                blob_url = await blob_svc.upload_blob(
                    user_id=user.user_id,
                    filename=filename,
                    data=file_bytes,
                    content_type=content_type,
                )
            finally:
                await blob_svc.close()

            # ---- 2. Extract text ----
            text = DocumentExtractionService.extract(file_bytes, filename)

            # ---- 3. Resolve session_id for document isolation ----
            thread_store = current_app.config.get("thread_store")
            session_id = ""
            if thread_store:
                try:
                    session_id = await thread_store.get_or_create_session_id(user.user_id)
                except Exception:
                    logger.debug("session_id lookup failed for user=%s", user.user_id, exc_info=True)

            # ---- 4. Chunk with overlap ----
            chunker = ChunkingService()
            chunks = chunker.create_chunks(
                text=text,
                document_id=filename,
                user_id=user.user_id,
                session_id=session_id,
            )

            # ---- 5. Index into Azure AI Search (with write guard) ----
            lock_mgr = current_app.config.get("lock_manager")
            from app.concurrency.index_write_guard import IndexWriteGuard

            guard = IndexWriteGuard(lock_mgr)

            indexer = SearchIndexingService()
            try:
                async with guard.acquire(user.user_id):
                    await indexer.index_chunks(chunks)
            finally:
                await indexer.close()

    except TimeoutError:
        logger.warning("Upload timed out for %s (user=%s) – Azure may be unreachable", filename, user.user_id)
        return jsonify({"error": "Azure is temporarily unreachable. Please try again shortly."}), 503
    except Exception as exc:
        logger.exception("Upload pipeline failed for user=%s file=%s", user.user_id, filename)
        return jsonify({"error": str(exc)}), 500

    # ---- 5. Build response ----
    resp = DocumentUploadResponse(
        document_id=filename,
        filename=filename,
        chunk_count=len(chunks),
        message="Document uploaded and indexed successfully.",
    )

    logger.info(
        "Uploaded %s for user=%s (%d chunks)",
        filename, user.user_id, len(chunks),
    )
    return jsonify(resp.model_dump(mode="json")), 201