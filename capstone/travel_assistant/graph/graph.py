"""LangGraph graph compilation and execution.

Defines the complete graph structure, compiles it, and provides execution interface.

TELEMETRY: All execution is automatically traced to Phoenix for observability.
Access traces at: http://localhost:6006/ (requires Phoenix running)
"""

import logging
import traceback
from dotenv import load_dotenv

# Load environment variables from .env file (must be before imports that use them)
load_dotenv()

from langgraph.graph import StateGraph, START, END
from langgraph.graph.state import CompiledStateGraph

# Initialize telemetry (tracing to Phoenix)
from ..telemetry import init_telemetry
init_telemetry(project_name="Travel Assistant")

from .state import AgentState
from .nodes import (
    node_hydrate,
    node_router,
    node_general_reply,
    node_location_suggester,
    node_weather_analyzer,
    node_critic,
    node_location_detail,
    node_location_detail_narrator,
    node_reply_narrator,
    node_error_handler,
)
from ..memory_manager import extract_and_save_conversation
from .retrieval import (
    node_rag_retriever,
    node_memory_searcher,
)
from .edges import (
    route_after_router,
    route_after_rag_retriever,
    route_after_memory_searcher,
    get_next_phase_after_retrieval,
    route_after_location_suggester,
    route_after_weather_analyzer,
    route_after_critic,
    route_after_location_detail,
    route_after_general_reply,
    route_after_reply_narrator,
    route_after_error_handler,
)


logger = logging.getLogger(__name__)


def node_save_and_end(state: AgentState):
    """Save state, extract learnings with Mem0, persist to DB, and end graph execution."""
    logger.info("[Save & End] Finalizing conversation turn")

    # Store reply in messages
    if state.get("reply"):
        state["messages"] = state.get("messages", [])
        state["messages"].append({
            "role": "assistant",
            "content": str(state["reply"])
        })

    # Update previous candidates for future follow-ups
    if state.get("location_candidates"):
        candidates_data = state["location_candidates"]
        # Extract place names from LocationSuggesterOutput
        previous = [candidate.place_name for candidate in candidates_data.candidates]
        state["previous_candidates"] = previous

    # ===== OUTPUT REDACTION =====
    # Extract reply text and redact PII before storage
    reply_str = ""
    if state.get("reply"):
        reply_str = state["reply"].message if hasattr(state["reply"], "message") else str(state["reply"])

    from ..guardrails import output_redactor

    redacted_reply, redacted_items = output_redactor.redact(reply_str)
    if redacted_items:
        logger.info(f"[Save & End] Redacted PII from output: {', '.join(redacted_items)}")

    # Extract and save conversation learnings to Mem0
    # Non-blocking: failures don't affect graph completion
    try:
        if state.get("reply"):
            extract_and_save_conversation(
                user_id=state["user_id"],
                user_message=state["user_message"],
                assistant_response=redacted_reply,
                session_id=state.get("session_id"),
            )
            logger.info("[Save & End] Conversation learnings extracted to Mem0")
    except Exception as e:
        logger.warning(f"[Save & End] Non-critical: Mem0 extraction failed: {str(e)}")

    # Save conversation turn to database for UI history
    # Non-blocking: failures don't affect graph completion
    try:
        if state.get("reply") and state.get("session_id") and state.get("user_id"):
            from ..db import DatabaseManager
            from ..rag.models import ConversationHistory

            # Collect metadata about this turn
            metadata = {
                "routing_decision": state.get("routing_decision"),
                "agents_used": state.get("agents_used", []),
                "rag_used": state.get("rag_used", False),
                "redacted_pii": redacted_items if redacted_items else None,
            }

            with DatabaseManager() as db:
                conversation_record = ConversationHistory(
                    session_id=state["session_id"],
                    user_id=state["user_id"],
                    user_message=state["user_message"],
                    assistant_reply=redacted_reply,  # Store redacted version
                    reply_metadata=metadata,
                )
                db.add(conversation_record)
                db.commit()
                logger.info(f"[Save & End] Conversation turn saved to database (id={conversation_record.id})")
    except Exception as e:
        logger.warning(f"[Save & End] Non-critical: Database save failed: {str(e)}")

    logger.info("[Save & End] Conversation turn complete")
    return state


def build_graph() -> StateGraph:
    """
    Build the LangGraph travel assistant graph.

    Graph structure:

    START
      ↓
    [Hydrate] → hydrate short-term (last 3 messages) + long-term (Mem0) context
      ↓
    [Router] → routes based on intent
      ├→ short_path=true
      │  └→ [General Reply] ──┐
      │                       ↓
      │                   [save_and_end] → [Mem0 extraction] → END
      │
      └→ multi-agent/detail paths
         ├→ [RAG Retriever]
         │  ├→ [Memory Searcher] (already has memory_context from hydrate)
         │  │  └→ [Next Phase] (routes based on is_detail_request)
         │  │     ├→ [Location Detail] → [Location Detail Narrator] ──┐
         │  │     └→ [Location Suggester] → [Weather Analyzer]        │
         │  │        → [Critic] → [Reply Narrator] ──────────────────┤
         │  │                                                          ↓
         │  │                                            [save_and_end] → [Mem0 extraction] → END

    Error handling:
    - Retry logic: max 3 retries per node for transient failures
    - Infinite loop prevention: LangGraph's recursion_limit=10
    - Errors route to error_handler → save_and_end → END
    """
    graph = StateGraph(AgentState)

    # ===== Add Nodes =====
    graph.add_node("hydrate", node_hydrate)
    graph.add_node("router", node_router)
    graph.add_node("general_reply", node_general_reply)
    graph.add_node("rag_retriever", node_rag_retriever)
    graph.add_node("memory_searcher", node_memory_searcher)
    graph.add_node("location_suggester", node_location_suggester)
    graph.add_node("weather_analyzer", node_weather_analyzer)
    graph.add_node("critic", node_critic)
    graph.add_node("location_detail", node_location_detail)
    graph.add_node("location_detail_narrator", node_location_detail_narrator)
    graph.add_node("reply_narrator", node_reply_narrator)
    graph.add_node("error_handler", node_error_handler)
    graph.add_node("save_and_end", node_save_and_end)

    # ===== Add Edges =====

    # Entry point: START → hydrate → router
    graph.add_edge(START, "hydrate")
    graph.add_edge("hydrate", "router")

    # Router routes to one of: general_reply, rag_retriever (for multi-agent/detail), error_handler
    # For multi-agent and detail paths, first retrieve RAG + memory
    graph.add_conditional_edges(
        "router",
        route_after_router,
        {
            "general_reply": "general_reply",
            "rag_retriever": "rag_retriever",  # Multi-agent path starts with retrieval
            "error_handler": "error_handler",
        },
    )

    # Short path (general_reply → save_and_end → END)
    graph.add_conditional_edges(
        "general_reply",
        route_after_general_reply,
        {
            "save_and_end": "save_and_end",
            "error_handler": "error_handler",
        },
    )

    # Retrieval nodes (for multi-agent and detail paths)
    # RAG retriever → Memory searcher → next phase (location_detail or location_suggester)
    graph.add_conditional_edges(
        "rag_retriever",
        route_after_rag_retriever,
        {
            "memory_searcher": "memory_searcher",
            "error_handler": "error_handler",
        },
    )

    graph.add_conditional_edges(
        "memory_searcher",
        route_after_memory_searcher,
        {
            "next_phase": "next_phase",
            "error_handler": "error_handler",
        },
    )

    # Intermediate node to route to detail or multi-agent
    graph.add_node("next_phase", lambda state: state)  # Pass-through node
    graph.add_conditional_edges(
        "next_phase",
        get_next_phase_after_retrieval,
        {
            "location_detail": "location_detail",
            "location_suggester": "location_suggester",
        },
    )

    # Detail path (location_detail → location_detail_narrator → save_and_end → END)
    graph.add_conditional_edges(
        "location_detail",
        route_after_location_detail,
        {
            "location_detail_narrator": "location_detail_narrator",
            "error_handler": "error_handler",
        },
    )

    graph.add_conditional_edges(
        "location_detail_narrator",
        route_after_reply_narrator,
        {
            "save_and_end": "save_and_end",
            "error_handler": "error_handler",
        },
    )

    # Multi-agent path (location_suggester → weather_analyzer → critic → reply_narrator → save_and_end → END)
    graph.add_conditional_edges(
        "location_suggester",
        route_after_location_suggester,
        {
            "weather_analyzer": "weather_analyzer",
            "error_handler": "error_handler",
        },
    )

    graph.add_conditional_edges(
        "weather_analyzer",
        route_after_weather_analyzer,
        {
            "critic": "critic",
            "error_handler": "error_handler",
        },
    )

    graph.add_conditional_edges(
        "critic",
        route_after_critic,
        {
            "reply_narrator": "reply_narrator",
            "error_handler": "error_handler",
        },
    )

    graph.add_conditional_edges(
        "reply_narrator",
        route_after_reply_narrator,
        {
            "save_and_end": "save_and_end",
            "error_handler": "error_handler",
        },
    )

    # Error handling (error_handler → save_and_end → END)
    graph.add_conditional_edges(
        "error_handler",
        route_after_error_handler,
        {
            "save_and_end": "save_and_end",
        },
    )

    # All paths end at save_and_end → END
    graph.add_edge("save_and_end", END)

    return graph


def compile_graph():
    """Compile the graph into an executable form."""
    graph = build_graph()
    compiled = graph.compile()
    logger.info("Travel assistant graph compiled successfully")
    return compiled


# Global compiled graph instance
compiled_graph: CompiledStateGraph = compile_graph()


async def run_graph(
    user_message: str,
    user_id: str,
    session_id: str,
    user_profile: dict = None,
    messages: list = None,
) -> dict:
    """
    Run the travel assistant graph end-to-end (stateless).

    Graph is stateless for conversation. Client maintains messages.

    INPUT VALIDATION: Validates user input against PII and prompt injection.
    Returns error immediately if validation fails.

    Args:
        user_message: User's input message
        user_id: Unique user identifier
        session_id: Unique session identifier
        user_profile: User profile (preferences, constraints)
        messages: Conversation history from client (short + medium term memory)
                  Graph appends new messages and returns updated list

    Returns:
        Final state dict with reply and updated messages
    """
    # ===== INPUT VALIDATION AT ENTRY =====
    from ..guardrails import input_guardrails

    input_result = input_guardrails.validate_input(user_message)
    if not input_result.passed:
        logger.warning(f"[Graph] Input validation failed: {input_result.reason}")
        return {
            "error": input_result.reason,
            "reply": {
                "message": f"Input validation failed: {input_result.reason}",
                "error": True
            },
            "messages": messages or [],
        }

    # Use sanitized input
    user_message = input_result.sanitized_input

    # Initialize state as dict for LangGraph execution
    initial_state: dict = {
        "user_message": user_message,
        "user_id": user_id,
        "session_id": session_id,
        "user_profile": user_profile or {},
        "messages": messages or [],  # Client responsibility
        "previous_candidates": [],
        "rag_chunks": [],
        "memory_context": [],
        "retry_count": 0,
        "max_retries": 3,
        "error": None,
    }

    logger.info(f"[Graph] Starting execution for user {user_id}, session {session_id}")
    logger.info(f"[Graph] User message: {user_message}")

    try:
        # Run the compiled graph with recursion_limit (prevents infinite loops)
        final_state = await compiled_graph.ainvoke(
            initial_state,
            config={"recursion_limit": 20}  # type: ignore
        )

        logger.info(f"[Graph] Execution complete. Error: {final_state.get('error')}")

        return final_state

    except Exception as e:
        logger.error(f"[Graph] Graph execution failed: {str(e)}")
        traceback.print_exc()
        return {
            "error": str(e),
            "reply": {
                "message": "An unexpected error occurred. Please try again.",
                "error": True,
            },
        }
