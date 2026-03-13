"""High-level async Agent v2 wrapper using the real ``azure-ai-agents`` SDK.

Encapsulates a single ``AgentDefinition`` plus the shared ``AgentsClient``.
Call ``run()`` to send a user message through a Foundry thread.  The agent
uses its built-in ``AzureAISearchTool`` to search the index; a per-run
OData **filter** ensures strict tenant isolation.

After each run, the wrapper inspects the run-step tool-call outputs to map
internal ``doc_N`` references back to actual document filenames by looking up
the search-index document IDs in the Azure AI Search index.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Dict, List, Optional

from azure.ai.agents.aio import AgentsClient
from azure.ai.agents.models import (
    AgentThreadCreationOptions,
    AsyncToolSet,
    AzureAISearchTool,
    ThreadMessageOptions,
)
from azure.search.documents.aio import SearchClient

from app.agents.agent_definition import AgentDefinition

logger = logging.getLogger(__name__)

# Retry settings for transient Foundry / rate-limit failures
_MAX_RETRIES = 3
_BACKOFF_BASE = 2.0  # seconds


class AgentV2Client:
    """Manages conversation threads for one Foundry Agent v2 instance.

    Each call to ``run()`` creates a fresh thread with a **per-user**
    ``tool_resources`` override that applies an OData filter to the
    AzureAISearchTool, preventing cross-user data leakage.
    """

    def __init__(
        self,
        definition: AgentDefinition,
        agents_client: AgentsClient,
        search_client: Optional[SearchClient] = None,
    ) -> None:
        self._definition = definition
        self._client = agents_client
        self._search_client = search_client

    @property
    def agent_id(self) -> str:
        """Real Foundry agent ID (``asst_xxx``)."""
        return self._definition.foundry_agent_id

    async def run(
        self,
        user_message: str,
        user_id: str,
        thread_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create (or reuse) a thread, run the agent, and return a dict with
        ``answer``, ``citations``, and ``thread_id``.

        When *thread_id* is ``None`` a brand-new Foundry thread is created.
        When a valid *thread_id* is supplied the message is appended to that
        existing thread so conversation history is preserved.

        Retries up to ``_MAX_RETRIES`` times with exponential back-off
        when the agent run finishes in a non-completed status (e.g.
        rate-limited or transient platform error).
        """
        # Build per-run toolset with user-specific OData filter.
        safe_uid = self._sanitise_odata(user_id)
        odata_filter = f"user_id eq '{safe_uid}'"
        if session_id:
            safe_sid = self._sanitise_odata(session_id)
            odata_filter += f" and session_id eq '{safe_sid}'"

        last_status = "unknown"
        last_error = None

        for attempt in range(_MAX_RETRIES + 1):
            toolset = AsyncToolSet()
            toolset.add(
                AzureAISearchTool(
                    index_connection_id=self._definition.search_connection_id,
                    index_name=self._definition.search_index_name,
                    filter=odata_filter,
                )
            )

            # Reminder injected on every run so the agent doesn't
            # echo prior messages from thread history.
            _run_reminder = (
                "IMPORTANT: Respond ONLY to the latest user message. "
                "Do NOT repeat, quote, or summarise any previous assistant "
                "messages from this conversation. Give exactly ONE answer."
            )

            try:
                if thread_id:
                    # ── Reuse existing thread ──────────────────────────
                    await self._client.messages.create(
                        thread_id=thread_id,
                        role="user",
                        content=user_message,
                    )
                    result = await self._client.runs.create_and_process(
                        thread_id=thread_id,
                        agent_id=self.agent_id,
                        toolset=toolset,
                        additional_instructions=_run_reminder,
                    )
                else:
                    # ── Create a brand-new thread ──────────────────────
                    # (no additional_instructions needed – fresh thread
                    #  has no prior history to repeat)
                    messages = [
                        ThreadMessageOptions(role="user", content=user_message)
                    ]
                    result = await self._client.create_thread_and_process_run(
                        agent_id=self.agent_id,
                        thread=AgentThreadCreationOptions(messages=messages),
                        toolset=toolset,
                    )
            except Exception as exc:
                last_error = str(exc)
                last_status = "exception"
                logger.warning(
                    "Agent run attempt %d/%d raised %s: %s (agent=%s, filter=%s)",
                    attempt + 1,
                    _MAX_RETRIES + 1,
                    type(exc).__name__,
                    exc,
                    self.agent_id,
                    odata_filter,
                )
                if attempt < _MAX_RETRIES:
                    delay = _BACKOFF_BASE * (2 ** attempt)
                    await asyncio.sleep(delay)
                    continue
                break

            if result.status.value == "completed":
                # Success – extract only the LATEST assistant message
                answer_parts: list[str] = []
                raw_citations: List[Dict[str, Any]] = []
                thread_messages = self._client.messages.list(thread_id=result.thread_id)
                async for msg in thread_messages:
                    if msg.role == "assistant":
                        for block in msg.content:
                            if hasattr(block, "text"):
                                answer_parts.append(block.text.value)
                                raw_citations.extend(
                                    self._extract_citations(block.text)
                                )
                        # Messages come newest-first; stop after the
                        # first (= most recent) assistant message.
                        break

                answer = "\n".join(answer_parts) if answer_parts else (
                    "I'm sorry, I couldn't generate a response."
                )

                # Resolve doc_N references to real filenames via run steps
                filename_map = await self._resolve_filenames(
                    result.thread_id, result.id,
                )

                # Build structured citations and clean up inline markers
                citations, answer = self._build_citations(
                    raw_citations, answer, filename_map,
                )

                if attempt > 0:
                    logger.info(
                        "Agent %s succeeded on attempt %d/%d (thread=%s, filter=%s, citations=%d)",
                        self.agent_id,
                        attempt + 1,
                        _MAX_RETRIES + 1,
                        result.thread_id,
                        odata_filter,
                        len(citations),
                    )
                else:
                    logger.info(
                        "Agent %s responded (%d chars, thread=%s, filter=%s, citations=%d)",
                        self.agent_id,
                        len(answer),
                        result.thread_id,
                        odata_filter,
                        len(citations),
                    )
                return {
                    "answer": answer,
                    "citations": citations,
                    "thread_id": result.thread_id,
                }

            # Non-completed status – retry
            last_status = result.status.value
            last_error = getattr(result, "last_error", None)
            logger.warning(
                "Agent run attempt %d/%d failed: status=%s error=%s agent=%s run_id=%s thread=%s filter=%s",
                attempt + 1,
                _MAX_RETRIES + 1,
                last_status,
                last_error,
                self.agent_id,
                getattr(result, "id", "?"),
                getattr(result, "thread_id", "?"),
                odata_filter,
            )

            if attempt < _MAX_RETRIES:
                delay = _BACKOFF_BASE * (2 ** attempt)
                await asyncio.sleep(delay)

        # All retries exhausted
        logger.error(
            "Agent run exhausted retries: status=%s error=%s agent=%s filter=%s",
            last_status,
            last_error,
            self.agent_id,
            odata_filter,
        )
        return {
            "answer": f"I'm sorry, I couldn't generate a response at this time. (status={last_status})",
            "citations": [],
            "thread_id": thread_id,
        }

    # ------------------------------------------------------------------
    # Citation resolution helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_citations(text_block: Any) -> List[Dict[str, Any]]:
        """Pull citation info from a ``MessageTextContent.text`` object.

        The SDK exposes ``text.annotations`` when the agent cites search
        results.  Each annotation has a ``url_citation`` with ``url`` and
        ``title`` fields (both ``doc_N`` internal references).
        """
        citations: List[Dict[str, Any]] = []
        annotations = getattr(text_block, "annotations", None) or []
        for ann in annotations:
            url_cit = getattr(ann, "url_citation", None)
            if url_cit:
                citations.append({
                    "ref": getattr(url_cit, "url", "") or "",
                    "text": getattr(ann, "text", ""),
                })
                continue
            file_cit = getattr(ann, "file_citation", None)
            if file_cit:
                citations.append({
                    "ref": getattr(file_cit, "filename", "") or "",
                    "text": getattr(ann, "text", ""),
                })
        return citations

    async def _resolve_filenames(
        self, thread_id: str, run_id: str,
    ) -> Dict[str, str]:
        """Map ``doc_N`` references to real filenames via run-step tool outputs.

        After the agent run completes, the run-steps API exposes the
        ``azure_ai_search`` tool call outputs which include the actual
        search-index document IDs.  We look those IDs up in the search
        index to retrieve the ``document_id`` field (the filename).

        Returns a dict like ``{"doc_0": "Rules_Of_UNO.pdf", ...}``.
        """
        filename_map: Dict[str, str] = {}

        # Step 1: Extract search-index document IDs from run steps
        try:
            steps = self._client.run_steps.list(
                thread_id=thread_id, run_id=run_id,
            )
            async for step in steps:
                if step.type.value != "tool_calls":
                    continue
                for tc in step.step_details.tool_calls:
                    ais = getattr(tc, "azure_ai_search", None)
                    if not ais:
                        continue
                    output_str = ""
                    if isinstance(ais, dict):
                        output_str = ais.get("output", "") or ""
                    else:
                        output_str = getattr(ais, "output", "") or ""

                    if not output_str:
                        continue

                    # Extract document IDs from the output string
                    ids_match = re.search(
                        r"'ids':\s*\[([^\]]+)\]", output_str,
                    )
                    if not ids_match:
                        continue

                    doc_ids = [
                        s.strip().strip("'\"")
                        for s in ids_match.group(1).split(",")
                    ]
                    for i, doc_id in enumerate(doc_ids):
                        filename_map[f"doc_{i}"] = doc_id

        except Exception:
            logger.warning(
                "Failed to extract run-step tool outputs (thread=%s, run=%s)",
                thread_id, run_id, exc_info=True,
            )
            return filename_map

        if not filename_map or not self._search_client:
            return filename_map

        # Step 2: Look up each search-index document to get its filename
        resolved: Dict[str, str] = {}
        for ref, search_id in filename_map.items():
            try:
                doc = await self._search_client.get_document(
                    key=search_id,
                    selected_fields=["id", "document_id"],
                )
                fname = doc.get("document_id") or search_id
                resolved[ref] = fname
            except Exception:
                logger.debug(
                    "Could not look up search doc %s", search_id,
                    exc_info=True,
                )
                resolved[ref] = ref  # keep the doc_N as fallback

        logger.debug("Resolved doc refs: %s", resolved)
        return resolved

    @staticmethod
    def _build_citations(
        raw: List[Dict[str, Any]],
        answer: str,
        filename_map: Dict[str, str],
    ) -> tuple[List[Dict[str, Any]], str]:
        """Build structured citations using the resolved filename map.

        Each unique filename becomes one citation entry.  Inline
        ``【N:M†source】`` markers are stripped from the answer text.
        """
        # Collect unique filenames referenced in annotations
        seen_filenames: Dict[str, int] = {}  # filename → citation index
        citations: List[Dict[str, Any]] = []

        for cit in raw:
            ref = cit.get("ref", "")  # e.g. "doc_2"
            fname = filename_map.get(ref, "")
            if not fname or fname in seen_filenames:
                continue
            idx = len(citations) + 1
            seen_filenames[fname] = idx
            citations.append({
                "chunkId": str(idx),
                "documentId": fname,
                "filename": fname,
                "snippet": "",
                "score": 0,
            })

        # Strip inline markers 【3:1†source】 from the answer
        answer = re.sub(r"【\d+:\d+†[^】]*】", "", answer)

        # Deduplicate repeated lines (agent sometimes echoes prior
        # refusal messages from thread history).
        answer = _deduplicate_lines(answer)

        return citations, answer

    @staticmethod
    def _sanitise_odata(value: str) -> str:
        """Strip anything that could break an OData filter expression."""
        return re.sub(r"[^a-zA-Z0-9_@.\-]", "", value)


def _deduplicate_lines(text: str) -> str:
    """Collapse consecutive duplicate lines / paragraphs.

    The Foundry model sometimes echoes identical refusal lines from
    prior thread messages.  This strips them down to a single copy.
    """
    lines = text.split("\n")
    deduped: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and deduped and stripped == deduped[-1].strip():
            continue  # skip duplicate
        deduped.append(line)
    return "\n".join(deduped)