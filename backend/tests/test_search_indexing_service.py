"""Tests for SearchIndexingService (mocked Azure SDK)."""

from __future__ import annotations

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch

from app.models.chunk import Chunk
from app.services.search_indexing_service import SearchIndexingService


class TestSearchIndexingService:
    @pytest_asyncio.fixture
    async def svc(self):
        with (
            patch("app.services.search_indexing_service.DefaultAzureCredential") as MockCred,
            patch("app.services.search_indexing_service.SearchClient") as MockClient,
        ):
            mock_cred = MockCred.return_value
            mock_cred.close = AsyncMock()

            mock_instance = MockClient.return_value
            mock_instance.upload_documents = AsyncMock(return_value=[])
            mock_instance.close = AsyncMock()

            service = SearchIndexingService()
            yield service
            await service.close()

    @pytest.mark.asyncio
    async def test_index_chunks(self, svc):
        chunks = [
            Chunk(
                id="c1", document_id="d1", user_id="u1",
                content="Hello world", chunk_index=0, token_count=2,
            ),
        ]
        await svc.index_chunks(chunks)

    @pytest.mark.asyncio
    async def test_index_empty_list(self, svc):
        await svc.index_chunks([])  # should not raise