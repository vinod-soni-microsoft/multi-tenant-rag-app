"""Chunk data models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Chunk(BaseModel):
    """A single text chunk ready for Azure AI Search indexing."""

    id: str = Field(..., description="Unique chunk ID (document_id + session_id + chunk index)")
    document_id: str
    user_id: str
    session_id: str = Field(default="", description="Chat session that owns this chunk")
    content: str
    chunk_index: int
    token_count: int = 0