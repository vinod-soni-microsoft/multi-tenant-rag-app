"""Chat service – delegates to Foundry Agent v2 with built-in AzureAISearchTool.

The agent searches the Azure AI Search index natively via its tool.  Per-user
tenant isolation is enforced through an OData filter injected at run time
in ``AgentThreadCreationOptions.tool_resources``.

Thread persistence: when a ``ThreadStore`` is available the service will
resume the user's previous conversation thread instead of creating a fresh
one every time.  Thread metadata (title, timestamps) is stored for the
chat-history feature.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.agents.agent_pool_manager import AgentPoolManager
from app.agents.foundry_client import get_agents_client
from app.config import get_settings
from app.models.chat_message import ChatResponse
from app.services.thread_store import ThreadStore

logger = logging.getLogger(__name__)


class ChatService:
    """Routes the user query to the correct agent with optional thread reuse.

    No manual search or context stuffing: the agent uses its
    ``AzureAISearchTool`` to retrieve relevant documents directly.
    """

    def __init__(
        self,
        agent_pool: AgentPoolManager,
        thread_store: Optional[ThreadStore] = None,
    ) -> None:
        self._agent_pool = agent_pool
        self._thread_store = thread_store

    async def process_query(self, user_id: str, message: str) -> ChatResponse:
        """Run the user query through the assigned Foundry agent.

        1. Look up existing ``thread_id`` for this user (if thread store
           is configured).
        2. Select the agent version for this user (hash-based pool).
        3. Call the agent – it autonomously invokes its AzureAISearchTool
           with the per-user OData filter.
        4. Persist the returned ``thread_id`` for future calls.
        5. Save thread metadata (title = first user message) for history.
        6. Return ``ChatResponse`` including ``thread_id``.
        """
        # 1. Resolve existing thread (if any)
        thread_id: Optional[str] = None
        session_id: Optional[str] = None
        is_new_thread = True
        if self._thread_store:
            try:
                thread_id = await self._thread_store.get_thread_id(user_id)
                if thread_id:
                    is_new_thread = False
            except Exception:
                logger.debug("ThreadStore lookup failed for user=%s", user_id, exc_info=True)
            try:
                session_id = await self._thread_store.get_or_create_session_id(user_id)
            except Exception:
                logger.debug("session_id lookup failed for user=%s", user_id, exc_info=True)

        # 2. Select agent from the pool
        agent_client = await self._agent_pool.get_agent_for_user(user_id)

        # 3. Run the agent (with optional thread reuse)
        result = await agent_client.run(
            user_message=message,
            user_id=user_id,
            thread_id=thread_id,
            session_id=session_id,
        )

        answer = result["answer"]
        citations = result.get("citations", [])
        new_thread_id = result.get("thread_id")

        # 4. Persist thread_id for next call
        if self._thread_store and new_thread_id:
            try:
                await self._thread_store.save_thread_id(user_id, new_thread_id)
            except Exception:
                logger.debug("ThreadStore save failed for user=%s", user_id, exc_info=True)

            # 5. Save thread metadata for chat history
            try:
                title = message if is_new_thread else ""
                await self._thread_store.save_thread_metadata(
                    user_id, new_thread_id, title,
                )
            except Exception:
                logger.debug("ThreadStore metadata save failed for user=%s", user_id, exc_info=True)

            # 6. Persist citations for this assistant message
            try:
                await self._thread_store.append_message_citations(
                    new_thread_id, citations,
                )
            except Exception:
                logger.debug("ThreadStore citation save failed for thread=%s", new_thread_id, exc_info=True)

        logger.info(
            "Chat processed for user=%s via agent=%s (thread=%s, citations=%d)",
            user_id,
            agent_client.agent_id,
            new_thread_id,
            len(citations),
        )

        return ChatResponse(
            answer=answer,
            citations=citations,
            thread_id=new_thread_id,
        )

    async def new_chat(self, user_id: str) -> None:
        """Clear the stored thread for *user_id* so the next message starts fresh."""
        if self._thread_store:
            await self._thread_store.delete_thread_id(user_id)
            await self._thread_store.delete_session_id(user_id)

    async def list_history(self, user_id: str) -> List[Dict[str, Any]]:
        """Return the user's conversation history (thread metadata list)."""
        if not self._thread_store:
            return []
        try:
            return await self._thread_store.list_threads(user_id)
        except Exception:
            logger.debug("Failed to list thread history for user=%s", user_id, exc_info=True)
            return []

    async def resume_thread(self, user_id: str, thread_id: str) -> None:
        """Set *thread_id* as the active thread for *user_id*."""
        if self._thread_store:
            await self._thread_store.save_thread_id(user_id, thread_id)

    async def delete_history_entry(self, user_id: str, thread_id: str) -> None:
        """Delete a single thread from the user's history."""
        if self._thread_store:
            await self._thread_store.delete_thread_metadata(user_id, thread_id)

    async def get_thread_messages(
        self, user_id: str, thread_id: str,
    ) -> List[Dict[str, Any]]:
        """Fetch all messages from a Foundry thread.

        Returns a list of ``{role, content, citations?}`` dicts.
        Citations are restored from the thread store so that chat
        history displays filenames correctly.
        """
        import re

        settings = get_settings()
        try:
            client = await get_agents_client(settings.AZURE_FOUNDRY_ENDPOINT)
            messages_page = client.messages.list(thread_id=thread_id)
            result: List[Dict[str, Any]] = []
            async for msg in messages_page:
                content_parts: list[str] = []
                for block in msg.content:
                    if hasattr(block, "text"):
                        content_parts.append(block.text.value)
                if content_parts:
                    role = msg.role.value if hasattr(msg.role, "value") else str(msg.role)
                    content = "\n".join(content_parts)
                    # Strip inline citation markers for display
                    content = re.sub(r"\u3010\d+:\d+\u2020[^\u3011]*\u3011", "", content)
                    result.append({"role": role, "content": content})
            # Foundry returns newest-first; reverse to chronological order
            result.reverse()

            # Attach stored citations to assistant messages
            if self._thread_store:
                try:
                    citation_sets = await self._thread_store.get_thread_citations(thread_id)
                    assistant_msgs = [m for m in result if m["role"] == "assistant"]
                    for idx, amsg in enumerate(assistant_msgs):
                        if idx < len(citation_sets):
                            amsg["citations"] = citation_sets[idx]
                except Exception:
                    logger.debug(
                        "Failed to load citations for thread=%s",
                        thread_id, exc_info=True,
                    )

            return result
        except Exception:
            logger.warning("Failed to load messages for thread=%s", thread_id, exc_info=True)
            return []