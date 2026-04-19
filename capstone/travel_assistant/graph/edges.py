"""LangGraph edge and routing logic.

Conditional routing based on router flags and state.
"""

import logging
from .state import AgentState


logger = logging.getLogger(__name__)


def route_after_router(state: AgentState) -> str:
    """
    Route after router decision.

    Decision tree:
    1. If error → error_handler → END
    2. If use_short_path → general_reply → END
    3. If is_detail_request or multi-agent → rag_retriever → memory_searcher → [location_detail or location_suggester]
    """
    if state.get("error"):
        logger.info("[Router Edge] Error detected, routing to error handler")
        return "error_handler"

    router_flags = state.get("router_flags")
    if not router_flags:
        state["error"] = "Router did not produce output. Aborting."
        logger.error(state["error"])
        return "error_handler"

    # Short path (chitchat, meta questions)
    if router_flags.use_short_path:
        logger.info("[Router Edge] Short path selected (chitchat/meta)")
        return "general_reply"

    # Multi-agent path (includes both detail requests and recommendations)
    # Both paths need retrieval first
    logger.info("[Router Edge] Multi-agent path selected (retrieval needed)")
    return "rag_retriever"


def route_after_location_suggester(state: AgentState) -> str:
    """Route after location suggester."""
    if state.get("error"):
        logger.warning("[Location Suggester Edge] Error detected, routing to error handler")
        return "error_handler"

    if state.get("retry_count", 0) >= state.get("max_retries", 3):
        logger.error("[Location Suggester Edge] Max retries exceeded")
        return "error_handler"

    logger.info("[Location Suggester Edge] Proceeding to weather analyzer")
    return "weather_analyzer"


def route_after_weather_analyzer(state: AgentState) -> str:
    """Route after weather analyzer."""
    if state.get("error"):
        logger.warning("[Weather Analyzer Edge] Error detected, routing to error handler")
        return "error_handler"

    if state.get("retry_count", 0) >= state.get("max_retries", 3):
        logger.error("[Weather Analyzer Edge] Max retries exceeded")
        return "error_handler"

    logger.info("[Weather Analyzer Edge] Proceeding to critic")
    return "critic"


def route_after_critic(state: AgentState) -> str:
    """Route after critic."""
    if state.get("error"):
        logger.warning("[Critic Edge] Error detected, routing to error handler")
        return "error_handler"

    if state.get("retry_count", 0) >= state.get("max_retries", 3):
        logger.error("[Critic Edge] Max retries exceeded")
        return "error_handler"

    logger.info("[Critic Edge] Proceeding to reply narrator")
    return "reply_narrator"


def route_after_location_detail(state: AgentState) -> str:
    """Route after location detail (detail path only)."""
    if state.get("error"):
        logger.warning("[Location Detail Edge] Error detected, routing to error handler")
        return "error_handler"

    if state.get("retry_count", 0) >= state.get("max_retries", 3):
        logger.error("[Location Detail Edge] Max retries exceeded")
        return "error_handler"

    logger.info("[Location Detail Edge] Proceeding to location detail narrator")
    return "location_detail_narrator"


def route_after_general_reply(state: AgentState) -> str:
    """Route after general reply (short path only)."""
    if state.get("error"):
        logger.warning("[General Reply Edge] Error detected, routing to error handler")
        return "error_handler"

    if state.get("retry_count", 0) >= state.get("max_retries", 3):
        logger.error("[General Reply Edge] Max retries exceeded")
        return "error_handler"

    logger.info("[General Reply Edge] Short path complete, saving and ending")
    return "save_and_end"


def route_after_reply_narrator(state: AgentState) -> str:
    """Route after reply narrator (multi-agent path and detail path)."""
    if state.get("error"):
        logger.warning("[Reply Narrator Edge] Error detected, routing to error handler")
        return "error_handler"

    if state.get("retry_count", 0) >= state.get("max_retries", 3):
        logger.error("[Reply Narrator Edge] Max retries exceeded")
        return "error_handler"

    logger.info("[Reply Narrator Edge] Reply complete, saving and ending")
    return "save_and_end"


def route_after_error_handler(state: AgentState) -> str:
    """Route after error handler."""
    logger.info("[Error Handler Edge] Ending due to error")
    return "save_and_end"


def route_after_rag_retriever(state: AgentState) -> str:
    """Route after RAG retriever."""
    if state.get("error"):
        logger.warning("[RAG Retriever Edge] Error detected, routing to error handler")
        return "error_handler"

    if state.get("retry_count", 0) >= state.get("max_retries", 3):
        logger.error("[RAG Retriever Edge] Max retries exceeded")
        return "error_handler"

    logger.info("[RAG Retriever Edge] Proceeding to memory searcher")
    return "memory_searcher"


def route_after_memory_searcher(state: AgentState) -> str:
    """Route after memory searcher."""
    if state.get("error"):
        logger.warning("[Memory Searcher Edge] Error detected, routing to error handler")
        return "error_handler"

    if state.get("retry_count", 0) >= state.get("max_retries", 3):
        logger.error("[Memory Searcher Edge] Max retries exceeded")
        return "error_handler"

    # After both RAG and memory retrieval, proceed to next phase
    logger.info("[Memory Searcher Edge] Retrieval complete, proceeding to next phase")
    return "next_phase"


def get_next_phase_after_retrieval(state: AgentState) -> str:
    """
    Determine next phase after retrieval.

    If detail request: go to location_detail
    Otherwise (multi-agent): go to location_suggester
    """
    if state.get("is_detail_request"):
        logger.info("[Next Phase] Detail request detected, going to location_detail")
        return "location_detail"
    else:
        logger.info("[Next Phase] Multi-agent path, going to location_suggester")
        return "location_suggester"
