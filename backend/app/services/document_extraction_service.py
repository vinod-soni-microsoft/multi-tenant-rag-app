"""Extract text from uploaded files (PDF / plain-text)."""

from __future__ import annotations

import io
import logging

from PyPDF2 import PdfReader

logger = logging.getLogger(__name__)


class DocumentExtractionService:
    """Stateless service that extracts raw text from binary file data."""

    @staticmethod
    def extract(data: bytes, filename: str, content_type: str = "") -> str:
        """Return the full text extracted from *data*.

        Raises ``ValueError`` for unsupported file types.
        """
        ct = content_type.lower()
        fn = filename.lower()

        if ct == "application/pdf" or fn.endswith(".pdf"):
            return DocumentExtractionService._extract_pdf(data)
        if ct == "text/plain" or fn.endswith(".txt"):
            return DocumentExtractionService._extract_text(data)
        raise ValueError(
            f"Unsupported file type '{content_type or filename}'. "
            "Only PDF and TXT files are supported."
        )

    # ── private helpers ───────────────────────────────────────────────

    @staticmethod
    def _extract_pdf(data: bytes) -> str:
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                pages.append(text)
        full_text = "\n".join(pages).strip()
        logger.info("Extracted %d chars from PDF (%d pages)", len(full_text), len(reader.pages))
        return full_text

    @staticmethod
    def _extract_text(data: bytes) -> str:
        return data.decode("utf-8", errors="replace").strip()