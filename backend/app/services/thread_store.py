"""Thread persistence – abstract store with Redis and Cosmos DB backends.

Stores:
* A single **active** mapping per user:  ``user_id  →  thread_id``
* A single **active session** per user:  ``user_id  →  session_id``
* A **history** list of all threads per user with metadata (title, timestamps)

Both implementations honour a TTL so stale threads are cleaned up
automatically (default 30 minutes for the active pointer, 7 days for history).
"""

from __future__ import annotations

import abc
import json
import logging
import time
import uuid
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Default thread TTL in seconds (30 minutes for active, 7 days for history)
_DEFAULT_TTL = 1800
_HISTORY_TTL = 7 * 24 * 3600  # 7 days


# ── Abstract interface ────────────────────────────────────────────────

class ThreadStore(abc.ABC):
    """Protocol every thread-persistence backend must implement."""

    @abc.abstractmethod
    async def get_thread_id(self, user_id: str) -> Optional[str]:
        """Return the active ``thread_id`` for *user_id*, or ``None``."""

    @abc.abstractmethod
    async def save_thread_id(self, user_id: str, thread_id: str) -> None:
        """Persist a ``thread_id`` for *user_id* (with TTL)."""

    @abc.abstractmethod
    async def delete_thread_id(self, user_id: str) -> None:
        """Remove the stored ``thread_id`` for *user_id*."""

    # ── Session ID (per-session document isolation) ───────────────────

    @abc.abstractmethod
    async def get_session_id(self, user_id: str) -> Optional[str]:
        """Return the active ``session_id`` for *user_id*, or ``None``."""

    @abc.abstractmethod
    async def save_session_id(self, user_id: str, session_id: str) -> None:
        """Persist a ``session_id`` for *user_id* (with TTL)."""

    @abc.abstractmethod
    async def delete_session_id(self, user_id: str) -> None:
        """Remove the stored ``session_id`` for *user_id*."""

    @abc.abstractmethod
    async def get_or_create_session_id(self, user_id: str) -> str:
        """Return the active session_id, creating one if absent."""

    @abc.abstractmethod
    async def save_thread_metadata(
        self, user_id: str, thread_id: str, title: str,
    ) -> None:
        """Store metadata for a thread in the user's history list."""

    @abc.abstractmethod
    async def list_threads(self, user_id: str) -> List[Dict[str, Any]]:
        """Return all thread metadata for *user_id*, newest first."""

    @abc.abstractmethod
    async def delete_thread_metadata(
        self, user_id: str, thread_id: str,
    ) -> None:
        """Remove a single thread entry from the user's history."""

    @abc.abstractmethod
    async def append_message_citations(
        self, thread_id: str, citations: List[Dict[str, Any]],
    ) -> None:
        """Append a citation set for one assistant message to the thread."""

    @abc.abstractmethod
    async def get_thread_citations(
        self, thread_id: str,
    ) -> List[List[Dict[str, Any]]]:
        """Return all stored citation sets for *thread_id*, in order."""

    @abc.abstractmethod
    async def close(self) -> None:
        """Release underlying connections."""

    @property
    @abc.abstractmethod
    def backend_name(self) -> str:
        """Human-readable backend identifier (``redis`` | ``cosmosdb``)."""


# ── Redis implementation ──────────────────────────────────────────────

class RedisThreadStore(ThreadStore):
    """Store thread mappings in Redis with automatic key expiry."""

    def __init__(self, redis_url: str, ttl: int = _DEFAULT_TTL) -> None:
        self._redis_url = redis_url
        self._ttl = ttl
        self._redis = None

    async def connect(self) -> None:
        import redis.asyncio as aioredis

        self._redis = aioredis.from_url(
            self._redis_url, decode_responses=True,
        )
        logger.info("RedisThreadStore connected (%s)", self._redis_url)

    def _key(self, user_id: str) -> str:
        return f"thread:{user_id}"

    def _history_key(self, user_id: str) -> str:
        return f"thread_history:{user_id}"

    async def get_thread_id(self, user_id: str) -> Optional[str]:
        if not self._redis:
            return None
        return await self._redis.get(self._key(user_id))

    async def save_thread_id(self, user_id: str, thread_id: str) -> None:
        if not self._redis:
            return
        await self._redis.set(self._key(user_id), thread_id, ex=self._ttl)

    async def delete_thread_id(self, user_id: str) -> None:
        if not self._redis:
            return
        await self._redis.delete(self._key(user_id))

    # ── Session ID (per-session document isolation) ───────────────────

    def _session_key(self, user_id: str) -> str:
        return f"session:{user_id}"

    async def get_session_id(self, user_id: str) -> Optional[str]:
        if not self._redis:
            return None
        return await self._redis.get(self._session_key(user_id))

    async def save_session_id(self, user_id: str, session_id: str) -> None:
        if not self._redis:
            return
        await self._redis.set(
            self._session_key(user_id), session_id, ex=self._ttl,
        )

    async def delete_session_id(self, user_id: str) -> None:
        if not self._redis:
            return
        await self._redis.delete(self._session_key(user_id))

    async def get_or_create_session_id(self, user_id: str) -> str:
        existing = await self.get_session_id(user_id)
        if existing:
            return existing
        new_id = uuid.uuid4().hex
        await self.save_session_id(user_id, new_id)
        return new_id

    # ── History ───────────────────────────────────────────────────────

    async def save_thread_metadata(
        self, user_id: str, thread_id: str, title: str,
    ) -> None:
        if not self._redis:
            return
        hkey = self._history_key(user_id)
        now = int(time.time())

        # Check if this thread already exists in history
        existing = await self._redis.hget(hkey, thread_id)
        if existing:
            # Update the updated_at timestamp only
            meta = json.loads(existing)
            meta["updated_at"] = now
            meta["title"] = title or meta.get("title", "Untitled")
        else:
            meta = {
                "thread_id": thread_id,
                "title": title[:120] if title else "Untitled",
                "created_at": now,
                "updated_at": now,
            }
        await self._redis.hset(hkey, thread_id, json.dumps(meta))
        await self._redis.expire(hkey, _HISTORY_TTL)

    async def list_threads(self, user_id: str) -> List[Dict[str, Any]]:
        if not self._redis:
            return []
        hkey = self._history_key(user_id)
        raw = await self._redis.hgetall(hkey)
        threads = [json.loads(v) for v in raw.values()]
        threads.sort(key=lambda t: t.get("updated_at", 0), reverse=True)
        return threads

    async def delete_thread_metadata(
        self, user_id: str, thread_id: str,
    ) -> None:
        if not self._redis:
            return
        await self._redis.hdel(self._history_key(user_id), thread_id)

    # ── Per-message citation storage ──────────────────────────────────

    def _citations_key(self, thread_id: str) -> str:
        return f"citations:{thread_id}"

    async def append_message_citations(
        self, thread_id: str, citations: List[Dict[str, Any]],
    ) -> None:
        if not self._redis:
            return
        key = self._citations_key(thread_id)
        await self._redis.rpush(key, json.dumps(citations))
        await self._redis.expire(key, _HISTORY_TTL)

    async def get_thread_citations(
        self, thread_id: str,
    ) -> List[List[Dict[str, Any]]]:
        if not self._redis:
            return []
        key = self._citations_key(thread_id)
        raw_items = await self._redis.lrange(key, 0, -1)
        return [json.loads(item) for item in raw_items]

    async def close(self) -> None:
        if self._redis:
            await self._redis.aclose()
            self._redis = None
            logger.info("RedisThreadStore closed")

    @property
    def backend_name(self) -> str:
        return "redis"


# ── Cosmos DB implementation ──────────────────────────────────────────

class CosmosThreadStore(ThreadStore):
    """Store thread mappings in Azure Cosmos DB with TTL-based expiry.

    Active-thread document::

        {
            "id":        "<user_id>",
            "user_id":   "<user_id>",   ← partition key
            "thread_id": "<thread_id>",
            "type":      "active",
            "ttl":       1800
        }

    History documents (one per thread)::

        {
            "id":        "hist_<thread_id>",
            "user_id":   "<user_id>",
            "thread_id": "<thread_id>",
            "type":      "history",
            "title":     "...",
            "created_at": 1710000000,
            "updated_at": 1710001000,
            "ttl":       604800
        }

    The Cosmos DB container **must** have the default TTL policy enabled
    so that the per-document ``ttl`` field is honoured.
    """

    def __init__(
        self,
        endpoint: str,
        database_name: str = "rag-threads",
        container_name: str = "sessions",
        ttl: int = _DEFAULT_TTL,
    ) -> None:
        self._endpoint = endpoint
        self._database_name = database_name
        self._container_name = container_name
        self._ttl = ttl
        self._container = None
        self._client = None

    async def connect(self) -> None:
        from azure.cosmos.aio import CosmosClient
        from azure.identity.aio import DefaultAzureCredential

        credential = DefaultAzureCredential()
        self._client = CosmosClient(self._endpoint, credential=credential)

        database = self._client.get_database_client(self._database_name)
        self._container = database.get_container_client(self._container_name)
        logger.info(
            "CosmosThreadStore connected (%s / %s / %s)",
            self._endpoint, self._database_name, self._container_name,
        )

    async def get_thread_id(self, user_id: str) -> Optional[str]:
        if not self._container:
            return None
        try:
            item = await self._container.read_item(
                item=user_id, partition_key=user_id,
            )
            return item.get("thread_id")
        except Exception:
            return None

    async def save_thread_id(self, user_id: str, thread_id: str) -> None:
        if not self._container:
            return
        doc = {
            "id": user_id,
            "user_id": user_id,
            "thread_id": thread_id,
            "type": "active",
            "ttl": self._ttl,
        }
        await self._container.upsert_item(doc)

    async def delete_thread_id(self, user_id: str) -> None:
        if not self._container:
            return
        try:
            await self._container.delete_item(
                item=user_id, partition_key=user_id,
            )
        except Exception:
            pass

    # ── Session ID (per-session document isolation) ───────────────────

    async def get_session_id(self, user_id: str) -> Optional[str]:
        if not self._container:
            return None
        doc_id = f"session_{user_id}"
        try:
            item = await self._container.read_item(
                item=doc_id, partition_key=user_id,
            )
            return item.get("session_id")
        except Exception:
            return None

    async def save_session_id(self, user_id: str, session_id: str) -> None:
        if not self._container:
            return
        doc = {
            "id": f"session_{user_id}",
            "user_id": user_id,
            "session_id": session_id,
            "type": "session",
            "ttl": self._ttl,
        }
        await self._container.upsert_item(doc)

    async def delete_session_id(self, user_id: str) -> None:
        if not self._container:
            return
        try:
            await self._container.delete_item(
                item=f"session_{user_id}", partition_key=user_id,
            )
        except Exception:
            pass

    async def get_or_create_session_id(self, user_id: str) -> str:
        existing = await self.get_session_id(user_id)
        if existing:
            return existing
        new_id = uuid.uuid4().hex
        await self.save_session_id(user_id, new_id)
        return new_id

    # ── History ───────────────────────────────────────────────────────

    async def save_thread_metadata(
        self, user_id: str, thread_id: str, title: str,
    ) -> None:
        if not self._container:
            return
        now = int(time.time())
        doc_id = f"hist_{thread_id}"

        # Try to read existing to preserve created_at
        created_at = now
        try:
            existing = await self._container.read_item(
                item=doc_id, partition_key=user_id,
            )
            created_at = existing.get("created_at", now)
        except Exception:
            pass

        doc = {
            "id": doc_id,
            "user_id": user_id,
            "thread_id": thread_id,
            "type": "history",
            "title": (title[:120] if title else "Untitled"),
            "created_at": created_at,
            "updated_at": now,
            "ttl": _HISTORY_TTL,
        }
        await self._container.upsert_item(doc)

    async def list_threads(self, user_id: str) -> List[Dict[str, Any]]:
        if not self._container:
            return []
        query = (
            "SELECT c.thread_id, c.title, c.created_at, c.updated_at "
            "FROM c WHERE c.user_id = @uid AND c.type = 'history' "
            "ORDER BY c.updated_at DESC"
        )
        params: List[Dict[str, Any]] = [{"name": "@uid", "value": user_id}]
        items: List[Dict[str, Any]] = []
        async for item in self._container.query_items(
            query=query,
            parameters=params,
            partition_key=user_id,
        ):
            items.append(item)
        return items

    async def delete_thread_metadata(
        self, user_id: str, thread_id: str,
    ) -> None:
        if not self._container:
            return
        try:
            await self._container.delete_item(
                item=f"hist_{thread_id}", partition_key=user_id,
            )
        except Exception:
            pass

    # ── Per-message citation storage ──────────────────────────────────

    async def append_message_citations(
        self, thread_id: str, citations: List[Dict[str, Any]],
    ) -> None:
        if not self._container:
            return
        doc_id = f"cit_{thread_id}"
        # user_id is not known here; use thread_id as partition key
        # Since we store under a dedicated doc, read-modify-write.
        existing: List[List[Dict[str, Any]]] = []
        try:
            item = await self._container.read_item(
                item=doc_id, partition_key=thread_id,
            )
            existing = item.get("citation_sets", [])
        except Exception:
            pass
        existing.append(citations)
        doc = {
            "id": doc_id,
            "user_id": thread_id,   # partition key
            "type": "citations",
            "citation_sets": existing,
            "ttl": _HISTORY_TTL,
        }
        await self._container.upsert_item(doc)

    async def get_thread_citations(
        self, thread_id: str,
    ) -> List[List[Dict[str, Any]]]:
        if not self._container:
            return []
        doc_id = f"cit_{thread_id}"
        try:
            item = await self._container.read_item(
                item=doc_id, partition_key=thread_id,
            )
            return item.get("citation_sets", [])
        except Exception:
            return []

    async def close(self) -> None:
        if self._client:
            await self._client.close()
            self._client = None
            self._container = None
            logger.info("CosmosThreadStore closed")

    @property
    def backend_name(self) -> str:
        return "cosmosdb"
