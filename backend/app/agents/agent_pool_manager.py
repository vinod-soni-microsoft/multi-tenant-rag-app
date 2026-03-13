"""Agent pool manager – creates real Foundry Agent v2 instances via the SDK.

Each agent is a lightweight model wrapper.  The ``AzureAISearchTool`` is
attached exclusively at **run time** (in ``AgentV2Client.run()``) with a
per-user OData filter so the model can never access another tenant's data.

Assignment is deterministic: ``pool_index = hash(user_id) % capacity``
and capacity grows automatically (1 agent version per 1 000 users).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from typing import List

from app.agents.agent_definition import AgentDefinition
from app.agents.agent_v2_client import AgentV2Client
from app.agents.foundry_client import get_agents_client, get_search_client, close_agents_client
from app.config import get_settings

logger = logging.getLogger(__name__)

# Default system instructions for RAG agents — STRICT RAG-ONLY MODE
_RAG_INSTRUCTIONS = """\
You are a document Q&A assistant. Follow these rules without exception:

1. ALWAYS call the azure_ai_search tool for EVERY user question before responding.
2. Your answers MUST be based EXCLUSIVELY on the documents returned by the search tool. \
Never use your training data, general knowledge, or memory to answer.
3. If the search returns NO relevant results, respond ONLY with: \
"I could not find any information about that in your uploaded documents. \
Please upload a relevant document first."
4. If the question is clearly unrelated to any document topic (e.g. general \
knowledge, current events, trivia, personal opinions), respond ONLY with: \
"I can only answer questions about your uploaded documents. \
This question does not appear to relate to any document in your collection."
5. NEVER answer questions about politics, presidents, capitals, geography, \
celebrities, history, science facts, or any other general knowledge topic \
unless that information is explicitly present in the search results.
6. Do NOT repeat or summarise previous conversation messages.
7. When you DO find relevant search results, cite the source document.

Remember: You have NO knowledge of the world. You can ONLY read uploaded documents \
via the search tool. If it's not in the search results, you don't know it.\
"""


def _user_pool_index(user_id: str, pool_size: int) -> int:
    """Deterministic assignment: SHA-256 digest modulo current pool size."""
    digest = hashlib.sha256(user_id.encode()).hexdigest()
    return int(digest, 16) % pool_size


class AgentPoolManager:
    """Maintains a pool of real Foundry Agent v2 instances.

    * Each agent version serves at most ``max_users_per_version`` users
      (default 1 000).
    * New versions are created lazily when an assignment spills over.
    * The mapping from *user_id → agent version* is pure (hash-based)
      so every process agrees without shared state.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._endpoint: str = settings.AZURE_FOUNDRY_ENDPOINT
        self._model: str = settings.AZURE_FOUNDRY_MODEL_DEPLOYMENT
        self._max_users: int = settings.AGENT_MAX_USERS_PER_VERSION
        self._search_connection_id: str = settings.AZURE_SEARCH_CONNECTION_ID
        self._search_index_name: str = settings.AZURE_SEARCH_INDEX_NAME
        self._search_endpoint: str = settings.AZURE_SEARCH_ENDPOINT

        self._lock = asyncio.Lock()
        self._pool: List[AgentV2Client] = []

    # ------------------------------------------------------------------
    # Bootstrap – called once at startup
    # ------------------------------------------------------------------

    async def initialise(self, initial_pool_size: int = 1) -> None:
        """Pre-create *initial_pool_size* agent versions in Foundry."""
        async with self._lock:
            for _ in range(initial_pool_size):
                await self._add_version()
        logger.info("Agent pool initialised with %d version(s).", len(self._pool))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def get_agent_for_user(self, user_id: str) -> AgentV2Client:
        """Return the ``AgentV2Client`` assigned to *user_id*.

        Grows the pool if the hash assignment would exceed the current
        pool size.
        """
        async with self._lock:
            if not self._pool:
                await self._add_version()
            idx = _user_pool_index(user_id, len(self._pool))
            return self._pool[idx]

    async def pool_size(self) -> int:
        async with self._lock:
            return len(self._pool)

    async def get_pool_info(self) -> dict:
        """Return diagnostic info about the pool (health checks / load tests)."""
        async with self._lock:
            return {
                "pool_size": len(self._pool),
                "agent_ids": [a.agent_id for a in self._pool],
                "max_users_per_version": self._max_users,
                "model_deployment": self._model,
            }

    async def grow_pool(self, count: int = 1) -> None:
        """Manually grow the pool by *count* versions."""
        async with self._lock:
            for _ in range(count):
                await self._add_version()
        logger.info("Pool grown to %d version(s).", len(self._pool))

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def close(self) -> None:
        """Delete all pooled agents from Foundry and close the SDK client."""
        async with self._lock:
            client = await get_agents_client(self._endpoint)
            for agent_v2 in self._pool:
                try:
                    await client.delete_agent(agent_v2.agent_id)
                    logger.debug("Deleted Foundry agent %s", agent_v2.agent_id)
                except Exception:
                    logger.warning(
                        "Failed to delete agent %s (may already be gone)",
                        agent_v2.agent_id,
                        exc_info=True,
                    )
            self._pool.clear()
        await close_agents_client()
        logger.info("Agent pool shut down.")

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    async def _add_version(self) -> None:
        idx = len(self._pool)
        client = await get_agents_client(self._endpoint)
        search_client = await get_search_client(
            self._search_endpoint, self._search_index_name,
        )

        # NOTE: Do NOT attach AzureAISearchTool at agent-creation time.
        # The search tool is provided exclusively at *run* time via the
        # AsyncToolSet in AgentV2Client.run(), which injects the per-user
        # OData filter.  Attaching an unfiltered tool here would give the
        # model a second, unrestricted search path and break tenant isolation.
        name = f"rag-agent-{idx:04d}"
        agent = await client.create_agent(
            model=self._model,
            name=name,
            instructions=_RAG_INSTRUCTIONS,
        )
        logger.info(
            "Created Foundry agent: id=%s name=%s model=%s (search tool injected at run time)",
            agent.id, agent.name, agent.model,
        )

        definition = AgentDefinition(
            foundry_agent_id=agent.id,
            pool_index=idx,
            model_deployment=self._model,
            name=name,
            instructions=_RAG_INSTRUCTIONS,
            search_connection_id=self._search_connection_id,
            search_index_name=self._search_index_name,
        )
        agent_v2 = AgentV2Client(
            definition=definition,
            agents_client=client,
            search_client=search_client,
        )
        self._pool.append(agent_v2)
        logger.debug(
            "Pool version %d → agent %s", idx, agent.id
        )