"""Agents sub-package – Foundry Agent v2 integration via azure-ai-agents SDK."""

from app.agents.agent_definition import AgentDefinition
from app.agents.agent_pool_manager import AgentPoolManager
from app.agents.agent_v2_client import AgentV2Client
from app.agents.foundry_client import get_agents_client, close_agents_client

__all__ = [
    "AgentDefinition",
    "AgentPoolManager",
    "AgentV2Client",
    "get_agents_client",
    "close_agents_client",
]