"""Tests for AgentPoolManager – 1-agent-per-1000-users rule."""

from __future__ import annotations

import pytest
import pytest_asyncio
from unittest.mock import patch, AsyncMock, MagicMock

from app.agents.agent_pool_manager import AgentPoolManager, _user_pool_index


class TestUserPoolIndex:
    def test_deterministic(self):
        idx1 = _user_pool_index("user-abc", 5)
        idx2 = _user_pool_index("user-abc", 5)
        assert idx1 == idx2

    def test_within_range(self):
        for i in range(100):
            idx = _user_pool_index(f"user-{i}", 10)
            assert 0 <= idx < 10


def _make_fake_agent(idx: int):
    """Return a mock object that looks like an SDK-created agent."""
    agent = MagicMock()
    agent.id = f"asst_fake_{idx:04d}"
    agent.name = f"rag-agent-{idx:04d}"
    agent.model = "gpt-4o"
    return agent


class TestAgentPoolManager:
    @pytest_asyncio.fixture
    async def pool(self):
        counter = {"n": 0}

        async def fake_create_agent(**kwargs):
            agent = _make_fake_agent(counter["n"])
            counter["n"] += 1
            return agent

        mock_client = AsyncMock()
        mock_client.create_agent = fake_create_agent
        mock_client.delete_agent = AsyncMock()

        async def fake_get_agents_client(endpoint):
            return mock_client

        with patch(
            "app.agents.agent_pool_manager.get_agents_client",
            side_effect=fake_get_agents_client,
        ), patch(
            "app.agents.agent_pool_manager.close_agents_client",
            new_callable=AsyncMock,
        ):
            mgr = AgentPoolManager()
            await mgr.initialise(initial_pool_size=2)
            yield mgr
            await mgr.close()

    @pytest.mark.asyncio
    async def test_pool_initialises(self, pool):
        assert await pool.pool_size() == 2

    @pytest.mark.asyncio
    async def test_get_agent_returns_client(self, pool):
        agent = await pool.get_agent_for_user("user-123")
        assert agent is not None
        assert hasattr(agent, "run")

    @pytest.mark.asyncio
    async def test_same_user_gets_same_agent(self, pool):
        a1 = await pool.get_agent_for_user("user-abc")
        a2 = await pool.get_agent_for_user("user-abc")
        assert a1 is a2

    @pytest.mark.asyncio
    async def test_grow_pool(self, pool):
        await pool.grow_pool(3)
        assert await pool.pool_size() == 5