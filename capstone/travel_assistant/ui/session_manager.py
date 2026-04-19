"""Session management for the Streamlit chat app."""

import uuid
import logging
from typing import List

from ..conversation import (
    get_conversation_history,
    get_user_sessions,
)

logger = logging.getLogger(__name__)


def new_session_id() -> str:
    """
    Generate a fresh UUID4 session identifier.

    Returns:
        UUID4 string
    """
    return str(uuid.uuid4())


def load_session_messages(session_id: str, user_id: str) -> List[dict]:
    """
    Load full conversation history for a session and reshape for Streamlit chat.

    Args:
        session_id: Session ID
        user_id: User ID

    Returns:
        List of messages in format [{"role": "user"|"assistant", "content": str}]
    """
    try:
        # Get full conversation history from DB
        history = get_conversation_history(session_id=session_id, user_id=user_id)

        # Reshape to chat message format
        messages = []
        for turn in history:
            messages.append({
                "role": "user",
                "content": turn["user_message"],
            })
            messages.append({
                "role": "assistant",
                "content": turn["assistant_reply"],
            })

        logger.info(f"[SessionMgr] Loaded {len(messages)} messages for session {session_id}")
        return messages

    except Exception as e:
        logger.error(f"[SessionMgr] Failed to load session messages: {str(e)}")
        return []


def list_user_sessions(user_id: str) -> List[dict]:
    """
    Get list of recent sessions for a user.

    Args:
        user_id: User ID

    Returns:
        List of session dicts: [{"session_id", "label", "last_message_at"}]
        Ordered most-recent first
    """
    try:
        sessions = get_user_sessions(user_id=user_id)
        logger.info(f"[SessionMgr] Retrieved {len(sessions)} sessions for user {user_id}")
        return sessions

    except Exception as e:
        logger.error(f"[SessionMgr] Failed to list sessions: {str(e)}")
        return []
