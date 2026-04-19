"""LangGraph node implementations.

Each node calls an agent, handles errors/retries, and updates state.
"""

import logging
from ..agents.router import route
from ..agents.general_reply import reply_to_general_question
from ..agents.location_suggester import suggest_locations
from ..agents.weather_analyzer import analyze_weather
from ..agents.critic import critique_candidates
from ..agents.location_detail import provide_location_details
from ..agents.reply_narrator import narrate_reply
from ..agents.location_detail_narrator import narrate_location_detail
from ..memory_manager import search_memories
from ..conversation import get_recent_messages_for_graph
from .state import AgentState

logger = logging.getLogger(__name__)

# ===== Node Configuration =====
MAX_RETRIES_PER_NODE = 3


# ===== Node Functions =====


async def node_hydrate(state: AgentState):
    """Hydrate state with short-term and long-term memory context.

    - Loads or extracts last 3 messages as short-term context
    - Searches Mem0 for long-term memories using enriched query
    - Stores both in state for downstream agents

    If messages are empty, attempts to load from database using session_id.
    """
    state["last_node"] = "hydrate"

    try:
        logger.info("[Hydrate] Starting state hydration")

        # Extract short-term context (last 3 messages)
        messages = state.get("messages", [])

        # If no messages provided, try loading from database
        if not messages and state.get("session_id") and state.get("user_id"):
            try:
                logger.info("[Hydrate] No messages provided, loading from database...")
                messages = get_recent_messages_for_graph(
                    session_id=state["session_id"],
                    user_id=state["user_id"],
                    num_turns=3,
                )
                state["messages"] = messages
                logger.info(f"[Hydrate] Loaded {len(messages)} messages from database")
            except Exception as e:
                logger.warning(f"[Hydrate] Failed to load from database: {str(e)}")
                messages = []

        short_term_messages = messages[-3:] if messages else []

        short_term_context = ""
        if short_term_messages:
            context_parts = []
            for msg in short_term_messages:
                role = msg.get("role", "unknown").upper()
                content = msg.get("content", "")
                context_parts.append(f"{role}: {content}")
            short_term_context = "\n".join(context_parts)

        state["short_term_context"] = short_term_context
        logger.info(f"[Hydrate] Short-term context extracted: {len(short_term_messages)} messages")

        # Build enriched query for long-term memory search
        user_message = state.get("user_message", "")
        user_profile = state.get("user_profile", {})

        enriched_query = user_message
        if short_term_context:
            enriched_query = f"Recent conversation:\n{short_term_context}\n\nNew query: {user_message}"

        if user_profile:
            profile_str = ", ".join([f"{k}: {v}" for k, v in user_profile.items()])
            enriched_query = f"{enriched_query}\n\nUser profile: {profile_str}"

        # Search long-term memories
        try:
            memories = search_memories(
                user_id=state.get("user_id", "unknown"),
                query=enriched_query,
                limit=5,
            )
            state["memory_context"] = memories if memories else []
            logger.info(f"[Hydrate] Retrieved {len(state['memory_context'])} long-term memories")
        except Exception as e:
            logger.warning(f"[Hydrate] Long-term memory search failed: {str(e)}")
            state["memory_context"] = []

        state["error"] = None
        logger.info("[Hydrate] State hydration complete")

    except Exception as e:
        logger.error(f"[Hydrate] Unexpected error during hydration: {str(e)}")
        state["error"] = f"Hydration failed: {str(e)}"
        state["short_term_context"] = ""
        state["memory_context"] = []

    return state


async def node_router(state: AgentState):
    """Router node: classifies user intent and sets routing flags."""
    state["last_node"] = "router"

    try:
        logger.info(f"[Router] Processing user message: {state['user_message']}")

        router_output = await route(
            user_message=state["user_message"],
            user_profile=state.get("user_profile"),
            session_context=_build_session_context(state),
        )
        state["router_flags"] = router_output
        state["is_detail_request"] = router_output.is_detail_request
        state["referenced_location"] = router_output.referenced_location

        # Set routing decision for metadata tracking
        state["routing_decision"] = "short_path" if router_output.use_short_path else "multi-agent"

        # Initialize agents_used list
        state["agents_used"] = []

        # Track if RAG is needed
        state["rag_used"] = router_output.need_rag

        state["error"] = None
        state["retry_count"] = 0

        logger.info(
            f"[Router] Route: {state['routing_decision']}, "
            f"Detail request: {router_output.is_detail_request}, "
            f"RAG needed: {router_output.need_rag}"
        )

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", MAX_RETRIES_PER_NODE):
            state["error"] = f"Router failed after {MAX_RETRIES_PER_NODE} retries: {str(e)}"
            logger.error(state["error"])
        else:
            logger.warning(f"[Router] Retry {state['retry_count']}/{MAX_RETRIES_PER_NODE}: {str(e)}")

    return state


async def node_general_reply(state: AgentState):
    """General reply node: lightweight response for short-path queries.

    Merges short-term context (last 3 messages) + long-term memory into single context string.
    """
    state["last_node"] = "general_reply"

    try:
        logger.info("[General Reply] Generating response for chitchat/meta question")

        # Build merged context for short path
        context_parts = []

        # Add short-term context if available
        short_term = state.get("short_term_context", "")
        if short_term:
            context_parts.append(f"Recent conversation:\n{short_term}")

        # Add long-term memories if available
        memory_context = state.get("memory_context", [])
        if memory_context:
            memories_str = "\n".join([
                m.get("content", str(m)) if isinstance(m, dict) else str(m)
                for m in memory_context
            ])
            context_parts.append(f"Long-term memory:\n{memories_str}")

        merged_context = "\n\n".join(context_parts) if context_parts else ""

        reply_text = await reply_to_general_question(
            user_message=state["user_message"],
            user_profile=state.get("user_profile"),
            context=merged_context,
        )

        state["reply"] = reply_text

        # Track agent usage
        if "agents_used" not in state:
            state["agents_used"] = []
        state["agents_used"].append("general_reply")

        state["error"] = None
        state["retry_count"] = 0
        logger.info("[General Reply] Response generated")

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", MAX_RETRIES_PER_NODE):
            state["error"] = f"General reply failed after {MAX_RETRIES_PER_NODE} retries: {str(e)}"
            logger.error(state["error"])
        else:
            logger.warning(f"[General Reply] Retry {state['retry_count']}/{MAX_RETRIES_PER_NODE}: {str(e)}")

    return state


async def node_location_suggester(state: AgentState):
    """Location suggester node: ranks 1-5 destination candidates.

    Merges short-term context + long-term memory + RAG chunks into single context string.
    """
    state["last_node"] = "location_suggester"

    try:
        logger.info("[Location Suggester] Generating location candidates")

        # Build merged context for multi-agent path
        context_parts = []

        # Add short-term context if available
        short_term = state.get("short_term_context", "")
        if short_term:
            context_parts.append(f"Recent conversation:\n{short_term}")

        # Add long-term memories if available
        memory_context = state.get("memory_context", [])
        if memory_context:
            memories_str = "\n".join([
                m.get("content", str(m)) if isinstance(m, dict) else str(m)
                for m in memory_context
            ])
            context_parts.append(f"Long-term memory:\n{memories_str}")

        # Add RAG chunks if available
        rag_chunks = state.get("rag_chunks", [])
        if rag_chunks:
            chunks_str = "\n".join([
                chunk.get("content", "") for chunk in rag_chunks
            ])
            context_parts.append(f"Travel guides:\n{chunks_str}")

        merged_context = "\n\n".join(context_parts) if context_parts else ""

        candidates = await suggest_locations(
            user_message=state["user_message"],
            user_profile=state.get("user_profile"),
            context=merged_context,
        )

        state["location_candidates"] = candidates

        # Track agent usage
        if "agents_used" not in state:
            state["agents_used"] = []
        state["agents_used"].append("location_suggester")

        # Track RAG usage
        if rag_chunks:
            state["rag_used"] = True

        state["error"] = None
        state["retry_count"] = 0
        logger.info(f"[Location Suggester] Generated {len(candidates.candidates)} candidates")

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", MAX_RETRIES_PER_NODE):
            state["error"] = f"Location suggester failed after {MAX_RETRIES_PER_NODE} retries: {str(e)}"
            logger.error(state["error"])
        else:
            logger.warning(f"[Location Suggester] Retry {state['retry_count']}/{MAX_RETRIES_PER_NODE}: {str(e)}")

    return state


async def node_weather_analyzer(state: AgentState):
    """Weather analyzer node: analyzes weather for candidates.

    Merges short-term context + long-term memory + RAG chunks into single context string.
    """
    state["last_node"] = "weather_analyzer"

    if not state.get("location_candidates"):
        state["error"] = "No location candidates to analyze weather for."
        logger.error(state["error"])
        return state

    try:
        logger.info("[Weather Analyzer] Analyzing weather for candidates")

        # Build merged context
        context_parts = []

        short_term = state.get("short_term_context", "")
        if short_term:
            context_parts.append(f"Recent conversation:\n{short_term}")

        memory_context = state.get("memory_context", [])
        if memory_context:
            memories_str = "\n".join([
                m.get("content", str(m)) if isinstance(m, dict) else str(m)
                for m in memory_context
            ])
            context_parts.append(f"Long-term memory:\n{memories_str}")

        rag_chunks = state.get("rag_chunks", [])
        if rag_chunks:
            chunks_str = "\n".join([
                chunk.get("content", "") for chunk in rag_chunks
            ])
            context_parts.append(f"Travel guides:\n{chunks_str}")

        merged_context = "\n\n".join(context_parts) if context_parts else ""

        weather_analysis = await analyze_weather(
            location_candidates=state["location_candidates"],
            user_message=state.get("user_message"),
            travel_dates=state.get("user_profile", {}).get("travel_dates"),
            context=merged_context,
        )

        state["weather_analysis"] = weather_analysis

        # Track agent usage
        if "agents_used" not in state:
            state["agents_used"] = []
        state["agents_used"].append("weather_analyzer")

        state["error"] = None
        state["retry_count"] = 0
        logger.info("[Weather Analyzer] Weather analysis complete")

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", MAX_RETRIES_PER_NODE):
            state["error"] = f"Weather analyzer failed after {MAX_RETRIES_PER_NODE} retries: {str(e)}"
            logger.error(state["error"])
        else:
            logger.warning(f"[Weather Analyzer] Retry {state['retry_count']}/{MAX_RETRIES_PER_NODE}: {str(e)}")

    return state


async def node_critic(state: AgentState):
    """Critic node: validates and re-ranks candidates.

    Merges short-term context + long-term memory + RAG chunks into single context string.
    """
    state["last_node"] = "critic"

    if not state.get("location_candidates") or not state.get("weather_analysis"):
        state["error"] = "Missing candidates or weather analysis for critic."
        logger.error(state["error"])
        return state

    try:
        logger.info("[Critic] Validating and assessing candidates")

        # Build merged context
        context_parts = []

        short_term = state.get("short_term_context", "")
        if short_term:
            context_parts.append(f"Recent conversation:\n{short_term}")

        memory_context = state.get("memory_context", [])
        if memory_context:
            memories_str = "\n".join([
                m.get("content", str(m)) if isinstance(m, dict) else str(m)
                for m in memory_context
            ])
            context_parts.append(f"Long-term memory:\n{memories_str}")

        rag_chunks = state.get("rag_chunks", [])
        if rag_chunks:
            chunks_str = "\n".join([
                chunk.get("content", "") for chunk in rag_chunks
            ])
            context_parts.append(f"Travel guides:\n{chunks_str}")

        merged_context = "\n\n".join(context_parts) if context_parts else ""

        critic_output = await critique_candidates(
            location_candidates=state["location_candidates"],
            weather_analysis=state["weather_analysis"],
            user_message=state["user_message"],
            user_profile=state.get("user_profile"),
            travel_dates=state.get("user_profile", {}).get("travel_dates"),
            context=merged_context,
        )

        # Replace location candidates with critic's reassessed ones
        state["critic_output"] = critic_output
        state["location_candidates"] = critic_output.reassessed_candidates

        # Track agent usage
        if "agents_used" not in state:
            state["agents_used"] = []
        state["agents_used"].append("critic")

        state["error"] = None
        state["retry_count"] = 0
        logger.info(f"[Critic] Validation complete. Status: {critic_output.validation_summary}")

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", MAX_RETRIES_PER_NODE):
            state["error"] = f"Critic failed after {MAX_RETRIES_PER_NODE} retries: {str(e)}"
            logger.error(state["error"])
        else:
            logger.warning(f"[Critic] Retry {state['retry_count']}/{MAX_RETRIES_PER_NODE}: {str(e)}")

    return state


async def node_location_detail(state: AgentState):
    """Location detail node: provides in-depth guide for follow-up requests.

    Merges short-term context + long-term memory + RAG chunks into single context string.
    """
    state["last_node"] = "location_detail"

    location_name = state.get("referenced_location")
    if not location_name:
        state["error"] = "No referenced location for detail request."
        logger.error(state["error"])
        return state
    try:
        logger.info(f"[Location Detail] Fetching details for {location_name}")

        # Build merged context
        context_parts = []

        short_term = state.get("short_term_context", "")
        if short_term:
            context_parts.append(f"Recent conversation:\n{short_term}")

        memory_context = state.get("memory_context", [])
        if memory_context:
            memories_str = "\n".join([
                m.get("content", str(m)) if isinstance(m, dict) else str(m)
                for m in memory_context
            ])
            context_parts.append(f"Long-term memory:\n{memories_str}")

        rag_chunks = state.get("rag_chunks", [])
        if rag_chunks:
            chunks_str = "\n".join([
                chunk.get("content", "") for chunk in rag_chunks
            ])
            context_parts.append(f"Travel guides:\n{chunks_str}")

        merged_context = "\n\n".join(context_parts) if context_parts else ""

        location_detail = await provide_location_details(
            location_name=location_name,
            rag_chunks=state.get("rag_chunks", []),
            user_profile=state.get("user_profile"),
            user_message=state["user_message"],
            context=merged_context,
        )

        state["location_details"] = location_detail

        # Track agent usage
        if "agents_used" not in state:
            state["agents_used"] = []
        state["agents_used"].append("location_detail")

        state["error"] = None
        state["retry_count"] = 0
        logger.info(f"[Location Detail] Details generated for {location_name}")

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", MAX_RETRIES_PER_NODE):
            state["error"] = f"Location detail failed after {MAX_RETRIES_PER_NODE} retries: {str(e)}"
            logger.error(state["error"])
        else:
            logger.warning(f"[Location Detail] Retry {state['retry_count']}/{MAX_RETRIES_PER_NODE}: {str(e)}")

    return state


async def node_location_detail_narrator(state: AgentState):
    """Location detail narrator node: synthesizes detailed location response.

    Passes merged context (short-term + long-term memory) to narrator for personalized response.
    """
    state["last_node"] = "location_detail_narrator"

    if not state.get("location_details"):
        state["error"] = "No location details to narrate."
        logger.error(state["error"])
        return state

    try:
        logger.info("[Location Detail Narrator] Synthesizing detailed location response")

        # Build merged context
        context_parts = []

        short_term = state.get("short_term_context", "")
        if short_term:
            context_parts.append(f"Recent conversation:\n{short_term}")

        memory_context = state.get("memory_context", [])
        if memory_context:
            memories_str = "\n".join([
                m.get("content", str(m)) if isinstance(m, dict) else str(m)
                for m in memory_context
            ])
            context_parts.append(f"Long-term memory:\n{memories_str}")

        merged_context = "\n\n".join(context_parts) if context_parts else ""

        reply = await narrate_location_detail(
            location_details=state["location_details"],
            user_message=state["user_message"],
            user_profile=state.get("user_profile"),
            context=merged_context,
        )

        state["reply"] = reply

        # Track agent usage
        if "agents_used" not in state:
            state["agents_used"] = []
        state["agents_used"].append("location_detail_narrator")

        state["error"] = None
        state["retry_count"] = 0
        logger.info("[Location Detail Narrator] Response synthesized")

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", MAX_RETRIES_PER_NODE):
            state["error"] = f"Location detail narrator failed after {MAX_RETRIES_PER_NODE} retries: {str(e)}"
            logger.error(state["error"])
        else:
            logger.warning(f"[Location Detail Narrator] Retry {state['retry_count']}/{MAX_RETRIES_PER_NODE}: {str(e)}")

    return state


async def node_reply_narrator(state: AgentState):
    """Reply narrator node: synthesizes final user-facing response.

    Passes merged context (short-term + long-term memory) to narrator for personalized response.
    """
    state["last_node"] = "reply_narrator"

    if not state.get("location_candidates") or not state.get("weather_analysis"):
        state["error"] = "Missing candidates or weather analysis for narrator."
        logger.error(state["error"])
        return state

    try:
        logger.info("[Reply Narrator] Synthesizing final response")

        # Build merged context
        context_parts = []

        short_term = state.get("short_term_context", "")
        if short_term:
            context_parts.append(f"Recent conversation:\n{short_term}")

        memory_context = state.get("memory_context", [])
        if memory_context:
            memories_str = "\n".join([
                m.get("content", str(m)) if isinstance(m, dict) else str(m)
                for m in memory_context
            ])
            context_parts.append(f"Long-term memory:\n{memories_str}")

        merged_context = "\n\n".join(context_parts) if context_parts else ""

        reply = await narrate_reply(
            location_candidates=state["location_candidates"],
            weather_analysis=state["weather_analysis"],
            user_message=state["user_message"],
            user_profile=state.get("user_profile"),
            rag_metadata=state.get("rag_chunks", []),
            context=merged_context,
        )

        state["reply"] = reply

        # Track agent usage
        if "agents_used" not in state:
            state["agents_used"] = []
        state["agents_used"].append("reply_narrator")

        state["error"] = None
        state["retry_count"] = 0
        logger.info("[Reply Narrator] Response synthesized")

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", MAX_RETRIES_PER_NODE):
            state["error"] = f"Reply narrator failed after {MAX_RETRIES_PER_NODE} retries: {str(e)}"
            logger.error(state["error"])
        else:
            logger.warning(f"[Reply Narrator] Retry {state['retry_count']}/{MAX_RETRIES_PER_NODE}: {str(e)}")

    return state


# ===== Helper Functions =====


def _build_session_context(state: AgentState) -> str:
    """Build session context from message history for router."""
    messages = state.get("messages", [])
    if not messages:
        return ""

    # Include last 3 messages for context
    recent = messages[-3:]
    context_parts = []
    for msg in recent:
        role = msg.get("role", "unknown").upper()
        content = msg.get("content", "")
        context_parts.append(f"{role}: {content}")

    return "\n".join(context_parts)


def node_error_handler(state: AgentState):
    """Error handler node: logs and formats error state."""

    if state.get("error"):
        logger.error(f"[Error Handler] Last node: {state.get('last_node')}, Error: {state['error']}")
        # Could augment reply with error context if needed
        state["reply"] = {
            "message": f"I encountered an issue processing your request. Please try again. Error: {state['error']}",
            "error": True,
        }

    return state
