"""Tests for the /api/chat route."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch, MagicMock


class TestChatRoute:
    @pytest.mark.asyncio
    async def test_chat_returns_answer(self, client, auth_headers):
        fake_resp = MagicMock()
        fake_resp.model_dump.return_value = {
            "answer": "Hello from RAG",
            "citations": [],
        }

        with patch(
            "app.routes.chat_routes.ChatService"
        ) as MockChatSvc:
            instance = MockChatSvc.return_value
            instance.process_query = AsyncMock(return_value=fake_resp)

            resp = await client.post(
                "/api/chat",
                json={"message": "What is RAG?"},
                headers=auth_headers("user1"),
            )

        assert resp.status_code == 200
        data = await resp.get_json()
        assert data["answer"] == "Hello from RAG"

    @pytest.mark.asyncio
    async def test_chat_requires_auth(self, client):
        resp = await client.post("/api/chat", json={"message": "hi"})
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_chat_rejects_empty_message(self, client, auth_headers):
        resp = await client.post(
            "/api/chat",
            json={"message": ""},
            headers=auth_headers("u1"),
        )
        assert resp.status_code == 400