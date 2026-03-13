"""Tests for DistributedLockManager (mocked Redis)."""

from __future__ import annotations

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch

from app.concurrency.distributed_lock import DistributedLockManager


class TestDistributedLockManager:
    @pytest_asyncio.fixture
    async def lock_mgr(self):
        with patch("app.concurrency.distributed_lock.aioredis") as mock_redis_mod:
            fake_redis = AsyncMock()
            # First call succeeds (lock acquired)
            fake_redis.set = AsyncMock(return_value=True)
            fake_redis.eval = AsyncMock(return_value=1)
            mock_redis_mod.from_url.return_value = fake_redis

            mgr = DistributedLockManager()
            await mgr.connect()
            yield mgr
            await mgr.close()

    @pytest.mark.asyncio
    async def test_lock_acquire_and_release(self, lock_mgr):
        async with lock_mgr.lock("test-lock", timeout=5):
            lock_mgr.redis.set.assert_called_once()
        lock_mgr.redis.eval.assert_called_once()

    @pytest.mark.asyncio
    async def test_lock_timeout_raises(self):
        with patch("app.concurrency.distributed_lock.aioredis") as mock_mod:
            fake_redis = AsyncMock()
            fake_redis.set = AsyncMock(return_value=False)  # never acquired
            mock_mod.from_url.return_value = fake_redis

            mgr = DistributedLockManager()
            await mgr.connect()
            with pytest.raises(TimeoutError):
                async with mgr.lock("fail-lock", timeout=0.3, retry_interval=0.05):
                    pass  # pragma: no cover
            await mgr.close()