"""Settings routes – runtime toggle for the thread-persistence backend."""

from __future__ import annotations

import logging

from quart import Blueprint, current_app, jsonify, request

from app.auth.decorators import token_required

logger = logging.getLogger(__name__)

settings_bp = Blueprint("settings", __name__)


@settings_bp.route("/settings/thread-store", methods=["GET"])
@token_required
async def get_thread_store():
    """Return the currently active thread-store backend and available options."""
    stores = current_app.config.get("thread_stores", {})
    active = current_app.config.get("thread_store")
    active_name = active.backend_name if active else "none"

    return jsonify({
        "active": active_name,
        "available": list(stores.keys()),
    }), 200


@settings_bp.route("/settings/thread-store", methods=["PUT"])
@token_required
async def set_thread_store():
    """Switch the active thread-store backend at runtime.

    Request body::

        { "backend": "redis" | "cosmosdb" }
    """
    body = await request.get_json(force=True)
    backend = (body.get("backend") or "").strip().lower()

    stores = current_app.config.get("thread_stores", {})
    if backend not in stores:
        return jsonify({
            "error": f"Unknown backend '{backend}'. Available: {list(stores.keys())}",
        }), 400

    current_app.config["thread_store"] = stores[backend]
    logger.info("Thread-store backend switched to '%s'", backend)

    return jsonify({"active": backend}), 200
