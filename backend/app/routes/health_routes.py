"""Health-check route – no authentication required."""

from quart import Blueprint, current_app, jsonify

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
async def health_check():
    return jsonify({"status": "healthy"}), 200


@health_bp.route("/health/pool", methods=["GET"])
async def pool_info():
    """Return agent pool state – used by load tests and operational monitoring."""
    pool = current_app.config.get("agent_pool")
    if pool is None:
        return jsonify({"error": "Agent pool not initialised"}), 503
    info = await pool.get_pool_info()
    return jsonify(info), 200