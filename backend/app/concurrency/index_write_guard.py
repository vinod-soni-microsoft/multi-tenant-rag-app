"""Index write guard – ensures only one writer per user touches the
Azure AI Search index at a time.

Wraps ``DistributedLockManager`` with a user-scoped lock name.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, AsyncIterator

if TYPE_CHECKING:
    from app.concurrency.distributed_lock import DistributedLockManager

logger = logging.getLogger(__name__)


class IndexWriteGuard:
    """Serialises index writes per ``user_id`` using a Redis lock."""

    def __init__(self, lock_manager: "DistributedLockManager") -> None:
        self._lock_mgr = lock_manager

    @asynccontextmanager
    async def acquire(self, user_id: str, timeout: int = 60) -> AsyncIterator[None]:
        """Hold the per-user index-write lock for the duration of the block."""
        lock_name = f"index_write:{user_id}"
        async with self._lock_mgr.lock(lock_name, timeout=timeout):
            logger.debug("Index write guard acquired for user=%s", user_id)
            yield
        logger.debug("Index write guard released for user=%s", user_id)