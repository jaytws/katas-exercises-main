"""RAG and Memory retrieval nodes for the graph.

Fetches relevant chunks (RAG) and memories (Mem0) to augment agent context.
Memory: Client maintains messages, graph hydrates with enriched context.
"""

import logging
from ..rag.retriever import retrieve_chunks, retrieve_for_location
from ..memory_manager import search_memories
from ..context_builder import build_enriched_memory_query
from ..db import get_session
from .state import AgentState

logger = logging.getLogger(__name__)

# ===== Retrieval Configuration =====
DEFAULT_RAG_K = 5
DEFAULT_MEMORY_K = 3


async def node_rag_retriever(state: AgentState):
    """
    Retrieve relevant RAG chunks for user query.

    Called conditionally: if router_flags.need_rag == True

    Returns chunks matching the user's question + context.
    """
    state["last_node"] = "rag_retriever"

    router_flags = state.get("router_flags")
    if not router_flags or not router_flags.need_rag:
        logger.info("[RAG Retriever] Skipped (need_rag=false)")
        state["rag_chunks"] = []
        return state

    try:
        logger.info("[RAG Retriever] Retrieving relevant chunks")

        # Create a database session for this retrieval
        session = get_session()

        try:
            # Determine what to search for
            if state.get("is_detail_request") and state.get("referenced_location"):
                # Detail request: fetch location-specific guide
                logger.info(f"[RAG Retriever] Detail request for {state['referenced_location']}")
                chunks = retrieve_for_location(
                    location_name=state["referenced_location"],
                    session=session,
                    k=DEFAULT_RAG_K,
                )
            else:
                # General recommendation: fetch chunks matching user query
                chunks = retrieve_chunks(
                    query=state["user_message"],
                    session=session,
                    k=DEFAULT_RAG_K,
                    threshold=0.3,
                )
        finally:
            session.close()

        # Convert to dict format for state
        rag_chunks = [
            {
                "chunk_id": c.get("chunk_id"),
                "content": c.get("content"),
                "source_section": c.get("source_section"),
                "similarity": c.get("similarity"),
                "metadata": c.get("metadata", {}),
            }
            for c in chunks
        ]

        state["rag_chunks"] = rag_chunks
        state["error"] = None
        state["retry_count"] = 0

        logger.info(f"[RAG Retriever] Retrieved {len(rag_chunks)} chunks")

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", 3):
            logger.error(f"[RAG Retriever] Failed after {state['max_retries']} retries: {str(e)}")
            state["error"] = f"RAG retrieval failed: {str(e)}"
        else:
            logger.warning(f"[RAG Retriever] Retry {state['retry_count']}: {str(e)}")

    return state


async def node_memory_searcher(state: AgentState):
    """
    Search user's long-term memories (Mem0) with enriched context.

    Called conditionally: if router_flags.need_memory_search == True

    Uses three-layer enriched context:
    - Short-term: Last 5 messages (client provides)
    - Medium-term: User profile/preferences
    - Long-term: Mem0 semantic search

    Result augments agent context with historical learnings.
    """
    state["last_node"] = "memory_searcher"

    router_flags = state.get("router_flags")
    if not router_flags or not router_flags.need_memory_search:
        logger.info("[Memory Searcher] Skipped (need_memory_search=false)")
        state["memory_context"] = []
        return state

    try:
        logger.info("[Memory Searcher] Searching long-term memory via Mem0")

        # Build enriched query combining all three memory layers
        enriched_query = build_enriched_memory_query(
            user_message=state["user_message"],
            conversation_history=state.get("messages", []),
            user_profile=state.get("user_profile", {}),
        )

        # Search Mem0 with enriched context
        memories = search_memories(
            user_id=state["user_id"],
            query=enriched_query,
            limit=DEFAULT_MEMORY_K,
        )

        # Format for state
        state["memory_context"] = [
            {
                "content": m.get("content", m) if isinstance(m, dict) else str(m),
                "metadata": m.get("metadata", {}) if isinstance(m, dict) else {},
            }
            for m in memories
        ] if memories else []

        state["error"] = None
        state["retry_count"] = 0

        logger.info(f"[Memory Searcher] Retrieved {len(state['memory_context'])} memories")

    except Exception as e:
        state["retry_count"] = state.get("retry_count", 0) + 1
        if state["retry_count"] >= state.get("max_retries", 3):
            logger.error(f"[Memory Searcher] Failed after {state['max_retries']} retries: {str(e)}")
            state["error"] = f"Memory search failed: {str(e)}"
            state["memory_context"] = []
        else:
            logger.warning(f"[Memory Searcher] Retry {state['retry_count']}: {str(e)}")
            state["memory_context"] = []

    return state
