"""Tests for ChunkingService."""

import pytest
from app.services.chunking_service import ChunkingService


class TestChunkingService:
    def test_create_chunks_basic(self):
        svc = ChunkingService(chunk_size=20, overlap=5)
        chunks = svc.create_chunks(
            text="abcdefghij" * 5,  # 50 chars
            document_id="doc1",
            user_id="user1",
        )
        assert len(chunks) > 1
        for c in chunks:
            assert c.user_id == "user1"
            assert c.document_id == "doc1"
            assert len(c.content) <= 20

    def test_create_chunks_empty_text(self):
        svc = ChunkingService()
        chunks = svc.create_chunks(text="", document_id="d", user_id="u")
        assert chunks == []

    def test_create_chunks_short_text(self):
        svc = ChunkingService(chunk_size=100, overlap=10)
        chunks = svc.create_chunks(text="Hello", document_id="d", user_id="u")
        assert len(chunks) == 1
        assert chunks[0].content == "Hello"

    def test_chunk_ids_are_unique(self):
        svc = ChunkingService(chunk_size=10, overlap=2)
        chunks = svc.create_chunks(text="a" * 50, document_id="d", user_id="u")
        ids = [c.id for c in chunks]
        assert len(ids) == len(set(ids))

    def test_overlap_produces_redundancy(self):
        svc = ChunkingService(chunk_size=10, overlap=5)
        text = "0123456789ABCDEF"
        chunks = svc.create_chunks(text=text, document_id="d", user_id="u")
        # Second chunk should start at position 5 (overlap of 5)
        assert chunks[1].content.startswith("56789")