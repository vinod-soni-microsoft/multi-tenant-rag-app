"""Tests for the /api/upload route."""

from __future__ import annotations

import io

import pytest
from unittest.mock import AsyncMock, patch


class TestUploadRoute:
    @pytest.mark.asyncio
    async def test_upload_requires_auth(self, client):
        resp = await client.post("/api/upload")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_upload_requires_file(self, client, auth_headers):
        resp = await client.post(
            "/api/upload",
            headers=auth_headers("u1"),
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_upload_success(self, client, auth_headers):
        with (
            patch("app.routes.upload_routes.BlobStorageService") as MockBlob,
            patch("app.routes.upload_routes.SearchIndexingService") as MockIdx,
            patch("app.concurrency.index_write_guard.IndexWriteGuard") as MockGuard,
        ):
            blob_inst = MockBlob.return_value
            blob_inst.upload_blob = AsyncMock(return_value="https://blob/u1/test.txt")
            blob_inst.close = AsyncMock()

            idx_inst = MockIdx.return_value
            idx_inst.index_chunks = AsyncMock()
            idx_inst.close = AsyncMock()

            guard_inst = MockGuard.return_value
            # Make the async context manager work
            guard_inst.acquire.return_value.__aenter__ = AsyncMock()
            guard_inst.acquire.return_value.__aexit__ = AsyncMock(return_value=False)

            data = {"file": (io.BytesIO(b"Hello world"), "test.txt")}
            resp = await client.post(
                "/api/upload",
                headers=auth_headers("u1"),
                data=data,
            )

        assert resp.status_code == 201
        body = await resp.get_json()
        assert body["message"] == "Document uploaded and indexed successfully."