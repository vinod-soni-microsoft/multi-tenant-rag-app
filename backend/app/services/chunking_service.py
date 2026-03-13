"""Text chunking with configurable size and overlap."""

from __future__ import annotations

import hashlib
import logging
from typing import List

from app.models.chunk import Chunk

logger = logging.getLogger(__name__)

DEFAULT_CHUNK_SIZE = 1000  # characters
DEFAULT_OVERLAP = 200  # characters


class ChunkingService:
    """Splits text into overlapping chunks and returns ``Chunk`` models."""

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        overlap: int = DEFAULT_OVERLAP,
    ) -> None:
        if overlap >= chunk_size:
            raise ValueError("overlap must be smaller than chunk_size")
        self.chunk_size = chunk_size
        self.overlap = overlap

    # ── public API ────────────────────────────────────────────────────

    def chunk_text(self, text: str) -> List[str]:
        """Return raw text fragments with overlap."""
        if not text:
            return []
        chunks: List[str] = []
        start = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            chunks.append(text[start:end])
            start += self.chunk_size - self.overlap
        return chunks

    def create_chunks(
        self,
        text: str,
        user_id: str,
        document_id: str,
        session_id: str = "",
    ) -> List[Chunk]:
        """Chunk *text* and produce a list of ``Chunk`` models."""
        raw = self.chunk_text(text)
        chunks: List[Chunk] = []
        for idx, fragment in enumerate(raw):
            chunk_id = self._make_id(document_id, idx, session_id)
            chunks.append(
                Chunk(
                    id=chunk_id,
                    document_id=document_id,
                    user_id=user_id,
                    session_id=session_id,
                    content=fragment,
                    chunk_index=idx,
                    token_count=len(fragment.split()),
                )
            )
        logger.info(
            "Created %d chunks (size=%d, overlap=%d) for document %s (session=%s)",
            len(chunks), self.chunk_size, self.overlap, document_id, session_id,
        )
        return chunks

    # ── helpers ───────────────────────────────────────────────────────
    @staticmethod
    def _make_id(document_id: str, index: int, session_id: str = "") -> str:
        raw = f"{session_id}_{document_id}_{index}" if session_id else f"{document_id}_{index}"
        return hashlib.sha256(raw.encode()).hexdigest()[:24]