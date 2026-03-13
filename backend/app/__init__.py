"""
Multi-Tenant RAG Application – Quart app factory.
"""

from __future__ import annotations

import logging

from quart import Quart
from quart_cors import cors

from app.config import get_settings

logger = logging.getLogger(__name__)


def create_app() -> Quart:
    """Build and wire up the Quart application."""

    settings = get_settings()
    app = Quart(__name__)

    # ── CORS ───────────────────────────────────────────────────────────
    allowed = [o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()]
    app = cors(app, allow_origin=allowed)

    # ── Before / After request middleware ─────────────────────────────
    from app.middleware.request_id_middleware import inject_request_id
    from app.middleware.logging_middleware import log_request, log_response
    from app.middleware.tenant_isolation_middleware import extract_user_context

    app.before_request(inject_request_id)
    app.before_request(log_request)
    app.before_request(extract_user_context)
    app.after_request(log_response)

    # ── Blueprints / Routes ──────────────────────────────────────────
    from app.routes.health_routes import health_bp
    from app.routes.upload_routes import upload_bp
    from app.routes.chat_routes import chat_bp
    from app.routes.document_routes import document_bp
    from app.routes.settings_routes import settings_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(upload_bp, url_prefix="/api")
    app.register_blueprint(chat_bp, url_prefix="/api")
    app.register_blueprint(document_bp, url_prefix="/api")
    app.register_blueprint(settings_bp, url_prefix="/api")

    # ── Startup / Shutdown hooks ─────────────────────────────────────
    @app.before_serving
    async def _startup() -> None:
        logger.info("Application starting – initialising shared resources")

        # ── Distributed lock (Redis) ─────────────────────────────────
        from app.concurrency.distributed_lock import DistributedLockManager

        lock_mgr = DistributedLockManager()
        await lock_mgr.connect()
        app.config["lock_manager"] = lock_mgr

        # ── Thread-persistence stores ────────────────────────────────
        from app.services.thread_store import (
            RedisThreadStore,
            CosmosThreadStore,
        )

        stores: dict = {}  # backend_name → ThreadStore instance

        # Always initialise Redis (already used for locks)
        try:
            redis_store = RedisThreadStore(redis_url=settings.REDIS_URL)
            await redis_store.connect()
            stores["redis"] = redis_store
        except Exception:
            logger.warning("RedisThreadStore initialisation failed", exc_info=True)

        # Initialise Cosmos DB store if endpoint is configured
        if settings.COSMOS_DB_ENDPOINT:
            try:
                cosmos_store = CosmosThreadStore(
                    endpoint=settings.COSMOS_DB_ENDPOINT,
                    database_name=settings.COSMOS_DB_DATABASE_NAME,
                    container_name=settings.COSMOS_DB_CONTAINER_NAME,
                )
                await cosmos_store.connect()
                stores["cosmosdb"] = cosmos_store
            except Exception:
                logger.warning("CosmosThreadStore initialisation failed", exc_info=True)

        app.config["thread_stores"] = stores

        # Set the active store based on config (fall back to first available)
        preferred = settings.THREAD_STORE_BACKEND.lower()
        if preferred in stores:
            app.config["thread_store"] = stores[preferred]
        elif stores:
            fallback = next(iter(stores))
            app.config["thread_store"] = stores[fallback]
            logger.warning(
                "Preferred thread store '%s' unavailable, falling back to '%s'",
                preferred, fallback,
            )
        else:
            app.config["thread_store"] = None
            logger.warning("No thread store available – conversations will be stateless")

        # ── Agent pool ───────────────────────────────────────────────
        from app.agents.agent_pool_manager import AgentPoolManager

        pool = AgentPoolManager()
        try:
            await pool.initialise()
        except Exception:
            logger.warning(
                "Agent pool initialisation failed (Azure endpoint may be unreachable). "
                "Agents will be created lazily on first request.",
                exc_info=True,
            )
        app.config["agent_pool"] = pool

    @app.after_serving
    async def _shutdown() -> None:
        logger.info("Application shutting down – releasing resources")
        lock_mgr = app.config.get("lock_manager")
        if lock_mgr:
            await lock_mgr.close()
        # Close all thread stores
        for store in app.config.get("thread_stores", {}).values():
            await store.close()
        pool = app.config.get("agent_pool")
        if pool:
            await pool.close()
        # close_agents_client is called inside pool.close()

    return app