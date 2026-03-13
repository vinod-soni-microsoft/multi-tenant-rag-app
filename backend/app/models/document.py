"""Document-related data models."""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


class DocumentMetadata(BaseModel):
    """Metadata stored alongside each uploaded document."""

    id: str = Field(..., description="Unique document identifier")
    user_id: str = Field(..., description="Owner user ID")
    filename: str
    content_type: str = "application/octet-stream"
    blob_url: str = ""
    size_bytes: int = 0
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    chunk_count: int = 0
    status: str = "pending"  # pending | processing | indexed | error


class DocumentUploadResponse(BaseModel):
    """Response after a successful upload + index."""

    document_id: str
    filename: str
    chunk_count: int
    message: str = "Document uploaded and indexed successfully"