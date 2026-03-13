"""Tests for tenant-isolation middleware and user-scoping."""

from __future__ import annotations

import pytest


class TestTenantIsolation:
    @pytest.mark.asyncio
    async def test_health_is_public(self, client):
        resp = await client.get("/health")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_api_routes_require_auth(self, client):
        resp = await client.get("/api/documents")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_user_context_set_from_token(self, client, auth_headers):
        """With a dev token, the middleware should set UserContext on g."""
        from unittest.mock import AsyncMock, patch, MagicMock

        with patch(
            "app.routes.document_routes.BlobStorageService"
        ) as MockBlob:
            mock_inst = MockBlob.return_value
            mock_inst.list_user_blobs = AsyncMock(return_value=[])
            mock_inst.close = AsyncMock()

            resp = await client.get(
                "/api/documents",
                headers=auth_headers("isolation-user"),
            )

        assert resp.status_code == 200
        data = await resp.get_json()
        assert data["documents"] == []