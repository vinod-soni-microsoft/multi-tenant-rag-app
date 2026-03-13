"""Agent definition model – describes a Foundry Agent v2 instance.

Tracks the *real* Foundry agent ID returned by ``AgentsClient.create_agent()``.
No tokens, secrets, or credentials are stored here.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class AgentDefinition(BaseModel):
    """Immutable descriptor of a real Foundry Agent v2 instance.

    One ``AgentDefinition`` is shared by up to
    ``AGENT_MAX_USERS_PER_VERSION`` (default 1 000) users.
    """

    foundry_agent_id: str = Field(
        ..., description="The real Foundry agent ID (asst_xxx) from the SDK."
    )
    pool_index: int = Field(
        ..., ge=0, description="Zero-based index inside the pool."
    )
    model_deployment: str = Field(
        ..., description="Name of the model deployment (e.g. gpt-4o)."
    )
    name: str = Field(
        default="", description="Human-readable name for the agent."
    )
    instructions: str = Field(
        default="", description="System instructions given to the agent."
    )
    search_connection_id: str = Field(
        default="",
        description="Foundry connection ID for the AzureAISearchTool.",
    )
    search_index_name: str = Field(
        default="",
        description="Azure AI Search index name used by the tool.",
    )

    class Config:
        frozen = True