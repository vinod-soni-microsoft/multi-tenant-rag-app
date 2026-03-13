"""Chat message data models."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Incoming chat request from the frontend."""

    message: str = Field(..., min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    """Chat response returned to the frontend."""

    answer: str
    citations: List[dict] = []
    thread_id: Optional[str] = None