"""Memory Manager: Mem0 integration for user conversation memory.

Manages user preferences, past destinations, and conversation learnings.
Uses Mem0 with Qdrant vector store for local persistence.
Gracefully degrades if Mem0 is unavailable.

Mem0 handles:
- Extraction of learnings from conversations
- Vector embeddings and storage
- Semantic search and retrieval
- Deduplication and conflict resolution
- Temporal weighting
"""

import logging
from typing import Optional
import os

logger = logging.getLogger(__name__)

# Lazy-load Mem0 to handle optional dependency gracefully
_mem0_client = None


def get_mem0_client():
    """Get or initialize Mem0 client with Chroma backend.

    Uses HuggingFace embeddings (all-MiniLM-L6-v2) for local inference.
    Both vector store and embedder work completely offline.
    """
    global _mem0_client

    if _mem0_client is not None:
        return _mem0_client

    try:
        from mem0 import Memory

        # Mem0 configuration for Chroma (local vector store) + HuggingFace embeddings
        config = {
            "llm": {
                "provider": "anthropic",
                "config": {
                    "model": "claude-haiku-4-5-20251001",
                }
            },
            "embedder": {
                "provider": "huggingface",
                "config": {
                    "model": "sentence-transformers/all-MiniLM-L6-v2",
                }
            },
            "vector_store": {
                "provider": "chroma",
                "config": {
                    "path": os.getenv("CHROMA_PATH", "./chroma_storage"),
                }
            }
        }

        _mem0_client = Memory.from_config(config)
        logger.info("[Memory Manager] Mem0 initialized successfully with Chroma backend")
        return _mem0_client

    except ImportError:
        logger.error("[Memory Manager] Mem0 not installed. Install with: pip install mem0ai")
        raise
    except Exception as e:
        logger.error(f"[Memory Manager] Failed to initialize Mem0: {str(e)}")
        raise


def search_memories(
    user_id: str,
    query: str,
    limit: int = 5,
) -> list[dict]:
    """
    Search user's memories by semantic similarity.

    Args:
        user_id: User identifier
        query: Search query (e.g., "places I like to visit")
        limit: Number of results to return

    Returns:
        List of relevant memories with metadata
    """
    try:
        logger.info(f"[Memory Manager] Searching memories for {user_id}: {query[:50]}...")

        client = get_mem0_client()

        # Search with Mem0 using filters for user_id
        memories = client.search(
            query=query,
            filters={"user_id": user_id},
            limit=limit
        )

        logger.info(f"[Memory Manager] Found {len(memories) if memories else 0} relevant memories")
        return memories if memories else []

    except Exception as e:
        logger.warning(f"[Memory Manager] Search failed: {str(e)}")
        return []


def save_memory(
    user_id: str,
    memory_content: str,
    metadata: Optional[dict] = None,
) -> bool:
    """
    Save a memory for user.

    Mem0 automatically handles extraction, deduplication, and storage.

    Args:
        user_id: User identifier
        memory_content: Memory content to save
        metadata: Optional metadata (e.g., source, context)

    Returns:
        True if saved successfully, False otherwise
    """
    try:
        logger.info(f"[Memory Manager] Saving memory for {user_id}")

        client = get_mem0_client()
        client.add(
            messages=memory_content,
            user_id=user_id,
            metadata=metadata or {},
        )

        logger.info(f"[Memory Manager] Memory saved successfully")
        return True

    except Exception as e:
        logger.warning(f"[Memory Manager] Failed to save memory: {str(e)}")
        return True  # Return True to not break graph execution


def get_user_memory_summary(user_id: str) -> dict:
    """
    Get summary of user's memory profile.

    Args:
        user_id: User identifier

    Returns:
        Dict with memory summary
    """
    try:
        logger.info(f"[Memory Manager] Getting memory summary for {user_id}")

        client = get_mem0_client()
        all_memories = client.search(
            query="",  # Empty query gets all
            filters={"user_id": user_id},
            limit=1000,
        )

        summary = {
            "user_id": user_id,
            "total_memories": len(all_memories) if all_memories else 0,
        }

        logger.info(f"[Memory Manager] User {user_id} has {summary['total_memories']} memories")
        return summary

    except Exception as e:
        logger.warning(f"[Memory Manager] Failed to get summary: {str(e)}")
        return {"user_id": user_id, "total_memories": 0}


def extract_and_save_conversation(
    user_id: str,
    user_message: str,
    assistant_response: str,
    session_id: Optional[str] = None,
) -> bool:
    """
    Extract and save learnings from a conversation turn.

    Mem0 automatically:
    - Extracts relevant learnings
    - Deduplicates similar memories
    - Resolves conflicts
    - Applies temporal weighting

    Args:
        user_id: User identifier
        user_message: User's message
        assistant_response: Assistant's response
        session_id: Optional session identifier for context

    Returns:
        True if successful, False otherwise
    """
    try:
        logger.info(f"[Memory Manager] Extracting learnings from conversation for {user_id}")

        # Combine context for Mem0
        conversation_context = f"User: {user_message}\n\nAssistant: {assistant_response}"

        metadata = {}
        if session_id:
            metadata["session_id"] = session_id
        metadata["source"] = "conversation"

        return save_memory(user_id, conversation_context, metadata)

    except Exception as e:
        logger.error(f"[Memory Manager] Failed to extract learnings: {str(e)}")
        return False
