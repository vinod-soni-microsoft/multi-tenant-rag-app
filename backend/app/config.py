"""Application configuration loaded from environment variables via pydantic-settings."""

from __future__ import annotations

import os
from functools import lru_cache
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Central configuration – all values come from env-vars or .env file."""

    # ── Azure Storage ──────────────────────────────────────────────────
    AZURE_STORAGE_ACCOUNT_URL: str = Field(
        ..., description="https://<account>.blob.core.windows.net"
    )
    AZURE_STORAGE_CONTAINER_NAME: str = Field(default="user-documents")

    # ── Azure AI Search ────────────────────────────────────────────────
    AZURE_SEARCH_ENDPOINT: str = Field(
        ..., description="https://<service>.search.windows.net"
    )
    AZURE_SEARCH_INDEX_NAME: str = Field(default="rag-documents")

    # ── Azure AI Search – Foundry connection ─────────────────────────
    AZURE_SEARCH_CONNECTION_ID: str = Field(
        ...,
        description="Full ARM resource ID of the AI Search connection in the Foundry project",
    )

    # ── Microsoft Foundry / Agent v2 ──────────────────────────────────
    AZURE_FOUNDRY_ENDPOINT: str = Field(
        ..., description="Microsoft Foundry project endpoint"
    )
    AZURE_FOUNDRY_MODEL_DEPLOYMENT: str = Field(
        default="gpt-4o", description="Deployment name inside Foundry"
    )
    AGENT_MAX_USERS_PER_VERSION: int = Field(
        default=1000, description="One agent version per N users"
    )

    # ── Redis (distributed locking / rate-limiting) ───────────────────
    REDIS_URL: str = Field(default="redis://localhost:6379/0")

    # ── Thread-persistence backend (redis | cosmosdb) ─────────────────
    THREAD_STORE_BACKEND: str = Field(
        default="redis",
        description="Active thread-persistence backend: 'redis' or 'cosmosdb'",
    )

    # ── Cosmos DB (optional – needed when THREAD_STORE_BACKEND=cosmosdb) ─
    COSMOS_DB_ENDPOINT: str = Field(
        default="",
        description="https://<account>.documents.azure.com:443/",
    )
    COSMOS_DB_DATABASE_NAME: str = Field(default="rag-threads")
    COSMOS_DB_CONTAINER_NAME: str = Field(default="sessions")

    # ── JWT / Auth ─────────────────────────────────────────────────────
    JWT_AUDIENCE: str = Field(
        default="api://multi-tenant-rag",
        description="Expected JWT audience claim",
    )
    JWT_ISSUER: str = Field(
        default="",
        description="Expected JWT issuer (Entra ID issuer URL)",
    )
    ENTRA_TENANT_ID: str = Field(default="", description="Microsoft Entra tenant ID")
    ENTRA_CLIENT_ID: str = Field(default="", description="App registration client ID")

    # ── Application ───────────────────────────────────────────────────
    APP_ENV: str = Field(default="development")
    DEV_AUTH_ENABLED: bool = Field(
        default=True,
        description="Allow dev- prefixed tokens for simple auth (disable for real Entra ID auth)",
    )
    APP_PORT: int = Field(default=5000)
    LOG_LEVEL: str = Field(default="INFO")
    ALLOWED_ORIGINS: str = Field(
        default="http://localhost:3000",
        description="Comma-separated allowed CORS origins",
    )

    class Config:
        import pathlib as _pathlib
        _backend_dir = _pathlib.Path(__file__).resolve().parent.parent
        env_file = str(_backend_dir / ".env")
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Return a cached Settings instance (singleton)."""
    return Settings()


settings = get_settings()