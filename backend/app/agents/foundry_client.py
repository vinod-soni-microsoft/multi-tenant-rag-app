"""Foundry Agent v2 SDK client singleton.

Provides an ``AgentsClient`` instance backed by ``DefaultAzureCredential``.
Also provides a shared ``SearchClient`` for citation filename resolution.
"""

from __future__ import annotations

import logging
import os
from typing import Optional

from azure.identity.aio import DefaultAzureCredential
from azure.ai.agents.aio import AgentsClient
from azure.search.documents.aio import SearchClient

logger = logging.getLogger(__name__)

# Module-level singletons
_client: Optional[AgentsClient] = None
_credential: Optional[DefaultAzureCredential] = None
_search_client: Optional[SearchClient] = None


async def get_agents_client(endpoint: str) -> AgentsClient:
    """Return a cached ``AgentsClient`` for the given *endpoint*.

    Uses ``DefaultAzureCredential`` – Managed Identity in production,
    Azure CLI / env vars locally.  In local dev the IMDS credential is
    excluded so we don't waste ~0.5 s probing 169.254.169.254 on every
    token refresh.
    """
    global _client, _credential
    if _client is None:
        app_env = os.getenv("APP_ENV", "development")
        if app_env == "development":
            _credential = DefaultAzureCredential(
                exclude_managed_identity_credential=True,
            )
            logger.info(
                "Using DefaultAzureCredential (IMDS excluded – local dev)"
            )
        else:
            _credential = DefaultAzureCredential()
        _client = AgentsClient(endpoint=endpoint, credential=_credential)
        logger.info("AgentsClient initialised → %s", endpoint)
    return _client


async def close_agents_client() -> None:
    """Close the shared client + credential."""
    global _client, _credential, _search_client
    if _search_client is not None:
        await _search_client.close()
        _search_client = None
    if _client is not None:
        await _client.close()
        _client = None
    if _credential is not None:
        await _credential.close()
        _credential = None
    logger.info("AgentsClient closed.")


async def get_search_client(endpoint: str, index_name: str) -> SearchClient:
    """Return a cached ``SearchClient`` for citation filename lookups.

    Shares the same ``DefaultAzureCredential`` as the ``AgentsClient``.
    """
    global _search_client, _credential
    if _search_client is None:
        # Ensure credential is initialised
        if _credential is None:
            app_env = os.getenv("APP_ENV", "development")
            if app_env == "development":
                _credential = DefaultAzureCredential(
                    exclude_managed_identity_credential=True,
                )
            else:
                _credential = DefaultAzureCredential()
        _search_client = SearchClient(
            endpoint=endpoint,
            index_name=index_name,
            credential=_credential,
        )
        logger.info("SearchClient initialised → %s/%s", endpoint, index_name)
    return _search_client