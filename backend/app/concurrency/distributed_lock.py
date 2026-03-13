"""Async Redis-backed distributed lock manager.

Every lock is a simple Redis key with a TTL.
The ``acquire`` / ``release`` helpers use atomic SET NX + EX.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

import redis.asyncio as aioredis

from app.config import get_settings

logger = logging.getLogger(__name__)

_LOCK_PREFIX = "lock:"


class DistributedLockManager:
    """Thin wrapper around a shared ``redis.asyncio`` connection pool."""

    def __init__(self) -> None:
        self._redis: Optional[aioredis.Redis] = None

    async def connect(self) -> None:
        settings = get_settings()
        self._redis = aioredis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
        )
        logger.info("DistributedLockManager connected to Redis.")

    async def close(self) -> None:
        if self._redis:
            await self._redis.close()
            logger.info("DistributedLockManager disconnected.")

    @property
    def redis(self) -> aioredis.Redis:
        assert self._redis is not None, "Call connect() first"
        return self._redis

    @asynccontextmanager
    async def lock(
        self,
        name: str,
        timeout: int = 30,
        retry_interval: float = 0.15,
    ) -> AsyncIterator[str]:
        """Async context-manager that acquires and auto-releases a lock.

        Parameters
        ----------
        name:
            Human-readable lock name (will be prefixed with ``lock:``).
        timeout:
            Max seconds to hold the lock (also the SET EX value).
        retry_interval:
            Seconds between retry attempts.

        Yields
        ------
        str
            The unique lock value (UUID) – useful for debugging.
        """
        key = f"{_LOCK_PREFIX}{name}"
        value = str(uuid.uuid4())
        deadline = asyncio.get_event_loop().time() + timeout

        acquired = False
        while asyncio.get_event_loop().time() < deadline:
            acquired = await self.redis.set(key, value, nx=True, ex=timeout)
            if acquired:
                break
            await asyncio.sleep(retry_interval)

        if not acquired:
            raise TimeoutError(f"Could not acquire lock '{name}' within {timeout}s")

        logger.debug("Lock acquired: %s (value=%s)", key, value)
        try:
            yield value
        finally:
            # Release only if we still own the lock (compare-and-delete).
            lua = """
            if redis.call('get', KEYS[1]) == ARGV[1] then
                return redis.call('del', KEYS[1])
            else
                return 0
            end
            """
            await self.redis.eval(lua, 1, key, value)
            logger.debug("Lock released: %s", key)