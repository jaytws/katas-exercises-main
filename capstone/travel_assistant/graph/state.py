"""LangGraph state definition for travel assistant.

Defines the AgentState TypedDict that flows through the graph nodes.
All agent outputs and intermediate results stored here.

Memory Architecture (Client Responsibility Model):
- messages: Client maintains full conversation history. Graph reads from it,
  appends new user/assistant messages, returns updated list to client.
- memory_context: Long-term memories from Mem0, populated by memory_searcher
  using enriched query (messages[-5:] + user_profile + user_message).
- No DB queries per turn for messages (client owns persistence).
"""

from typing import Any, TypedDict
from ..models import (
    RouterOutput,
    LocationSuggesterOutput,
    WeatherAnalyzerOutput,
    CriticOutput,
    LocationDetailOutput,
)


class AgentState(TypedDict, total=False):
    """
    Complete state for the travel assistant graph.

    TypedDict for natural dict-like access in LangGraph.
    All fields are optional (total=False).
    """

    # ===== Session & User Context =====
    user_id: str
    session_id: str
    user_message: str
    user_profile: dict

    # ===== Message History =====
    messages: list[dict]
    short_term_context: str

    # ===== Session Memory (Follow-ups) =====
    previous_candidates: list[str]

    # ===== Routing & Control =====
    router_flags: RouterOutput
    is_detail_request: bool
    referenced_location: str

    # ===== Retrieval Results =====
    rag_chunks: list[dict]
    memory_context: list[dict]  # Long-term memories from Mem0 (enriched search)

    # ===== Agent Outputs (Multi-agent Path) =====
    location_candidates: LocationSuggesterOutput
    weather_analysis: WeatherAnalyzerOutput
    critic_output: CriticOutput

    # ===== Agent Outputs (Detail Path) =====
    location_details: LocationDetailOutput

    # ===== Final Reply =====
    reply: Any

    # ===== Error Handling & Retry Logic =====
    error: str
    retry_count: int
    max_retries: int
    last_node: str
