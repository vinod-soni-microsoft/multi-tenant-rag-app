"""Shared pytest fixtures for the multi-tenant RAG backend tests."""

from __future__ import annotations

import asyncio
import os
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio

# Ensure test-friendly env vars BEFORE importing app code
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("AZURE_STORAGE_ACCOUNT_URL", "https://fake.blob.core.windows.net")
os.environ.setdefault("AZURE_SEARCH_ENDPOINT", "https://fake.search.windows.net")
os.environ.setdefault("AZURE_FOUNDRY_ENDPOINT", "https://fake-ais.services.ai.azure.com/api/projects/test")
os.environ.setdefault("AZURE_FOUNDRY_MODEL_DEPLOYMENT", "gpt-4o")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("JWT_AUDIENCE", "api://test")
os.environ.setdefault("JWT_ISSUER", "https://sts.windows.net/test-tenant/")
os.environ.setdefault("ENTRA_TENANT_ID", "test-tenant")
os.environ.setdefault("ENTRA_CLIENT_ID", "test-client")

from app import create_app  # noqa: E402


@pytest.fixture(scope="session")
def event_loop():
    """Provide a session-scoped event loop for pytest-asyncio."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def app():
    """Create a test Quart app with mocked startup resources."""
    with (
        patch("app.concurrency.distributed_lock.DistributedLockManager.connect", new_callable=AsyncMock),
        patch("app.agents.agent_pool_manager.AgentPoolManager.initialise", new_callable=AsyncMock),
    ):
        application = create_app()
        async with application.test_app():
            yield application


@pytest_asyncio.fixture
async def client(app):
    """Return a Quart test client."""
    return app.test_client()


def _make_auth_header(user_id: str = "test-user-001") -> dict[str, str]:
    """Return an Authorization header using a dev-mode token."""
    return {"Authorization": f"Bearer dev-{user_id}"}


@pytest.fixture
def auth_headers():
    """Factory fixture: ``auth_headers("my-user")`` → dict with Bearer token."""
    return _make_auth_header