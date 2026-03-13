"""Chat route – delegates to Foundry Agent v2 with built-in AzureAISearchTool."""

from __future__ import annotations

import asyncio
import logging

from quart import Blueprint, current_app, jsonify, request

from app.auth.decorators import token_required
from app.auth.user_context import get_current_user
from app.models.chat_message import ChatRequest
from app.services.chat_service import ChatService

logger = logging.getLogger(__name__)

chat_bp = Blueprint("chat", __name__)


def _chat_service() -> ChatService:
    """Build a ChatService with the current agent pool and thread store."""
    return ChatService(
        agent_pool=current_app.config["agent_pool"],
        thread_store=current_app.config.get("thread_store"),
    )


@chat_bp.route("/chat", methods=["POST"])
@token_required
async def send_message():
    """Accept a user message, run the agent (with tool-based search), return the answer."""
    user = get_current_user()
    body = await request.get_json(force=True)

    try:
        req = ChatRequest(**body)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400

    chat_svc = _chat_service()

    try:
        async with asyncio.timeout(60):  # generous timeout for agent round-trip
            resp = await chat_svc.process_query(
                user_id=user.user_id,
                message=req.message,
            )
    except TimeoutError:
        logger.warning("Chat timed out for user=%s – Azure may be unreachable", user.user_id)
        return jsonify({"error": "Azure is temporarily unreachable. Please try again shortly."}), 503

    return jsonify(resp.model_dump(mode="json")), 200


@chat_bp.route("/chat/new", methods=["POST"])
@token_required
async def new_chat():
    """Clear the stored thread so the next message starts a fresh conversation."""
    user = get_current_user()
    chat_svc = _chat_service()
    await chat_svc.new_chat(user_id=user.user_id)
    return jsonify({"status": "ok"}), 200


# ── Chat-history endpoints ───────────────────────────────────────────


@chat_bp.route("/chat/history", methods=["GET"])
@token_required
async def list_history():
    """Return a list of past conversation threads for the current user."""
    user = get_current_user()
    chat_svc = _chat_service()
    threads = await chat_svc.list_history(user_id=user.user_id)
    return jsonify(threads), 200


@chat_bp.route("/chat/history/<thread_id>/resume", methods=["POST"])
@token_required
async def resume_thread(thread_id: str):
    """Set *thread_id* as the active conversation thread."""
    user = get_current_user()
    chat_svc = _chat_service()
    await chat_svc.resume_thread(user_id=user.user_id, thread_id=thread_id)
    return jsonify({"status": "ok", "thread_id": thread_id}), 200


@chat_bp.route("/chat/history/<thread_id>/messages", methods=["GET"])
@token_required
async def thread_messages(thread_id: str):
    """Fetch all messages for *thread_id* from the Foundry API."""
    user = get_current_user()
    chat_svc = _chat_service()
    messages = await chat_svc.get_thread_messages(
        user_id=user.user_id, thread_id=thread_id,
    )
    return jsonify(messages), 200


@chat_bp.route("/chat/history/<thread_id>", methods=["DELETE"])
@token_required
async def delete_history_entry(thread_id: str):
    """Remove a single thread from the user's history."""
    user = get_current_user()
    chat_svc = _chat_service()
    await chat_svc.delete_history_entry(user_id=user.user_id, thread_id=thread_id)
    return jsonify({"status": "ok"}), 200