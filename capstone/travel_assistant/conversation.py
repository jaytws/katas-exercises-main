"""Conversation history management for UI and session persistence."""

import logging
from typing import List, Optional
from datetime import datetime
from .db import DatabaseManager
from .rag.models import ConversationHistory

logger = logging.getLogger(__name__)


def get_conversation_history(
    session_id: str,
    user_id: Optional[str] = None,
    limit: int = 100,
) -> List[dict]:
    """
    Retrieve conversation history for a session.

    Args:
        session_id: Session identifier
        user_id: Optional user identifier for additional filtering
        limit: Maximum number of recent messages to retrieve

    Returns:
        List of conversation turns sorted by timestamp (oldest first)
        Each turn is a dict with keys: id, session_id, user_id, user_message, assistant_reply, created_at, metadata
    """
    try:
        with DatabaseManager() as db:
            query = db.query(ConversationHistory).filter(
                ConversationHistory.session_id == session_id
            )

            if user_id:
                query = query.filter(ConversationHistory.user_id == user_id)

            # Get most recent N records, sorted by creation time
            records = query.order_by(ConversationHistory.created_at).limit(limit).all()

            # Convert to dict format for API/UI consumption
            conversation = [
                {
                    "id": record.id,
                    "session_id": record.session_id,
                    "user_id": record.user_id,
                    "user_message": record.user_message,
                    "assistant_reply": record.assistant_reply,
                    "created_at": record.created_at.isoformat(),
                    "metadata": record.reply_metadata or {},
                }
                for record in records
            ]

            logger.info(f"[Conversation] Retrieved {len(conversation)} messages for session {session_id}")
            return conversation

    except Exception as e:
        logger.error(f"[Conversation] Failed to retrieve history: {str(e)}")
        return []


def get_recent_messages_for_graph(session_id: str, user_id: str, num_turns: int = 3) -> List[dict]:
    """
    Get recent conversation turns formatted as LangGraph messages.

    This is used by node_hydrate to load previous context into the graph state.

    Args:
        session_id: Session identifier
        user_id: User identifier
        num_turns: Number of recent turns to retrieve

    Returns:
        List of messages in LangGraph format: [{role: "user|assistant", content: "..."}]
    """
    try:
        with DatabaseManager() as db:
            # Get most recent N turns (each turn = 1 user msg + 1 assistant reply)
            records = (
                db.query(ConversationHistory)
                .filter(
                    ConversationHistory.session_id == session_id,
                    ConversationHistory.user_id == user_id,
                )
                .order_by(ConversationHistory.created_at.desc())
                .limit(num_turns)
                .all()
            )

            # Build message list (newest first from query, so reverse)
            messages = []
            for record in reversed(records):
                # Add user message
                messages.append({
                    "role": "user",
                    "content": record.user_message,
                })
                # Add assistant response
                messages.append({
                    "role": "assistant",
                    "content": record.assistant_reply,
                })

            logger.info(f"[Conversation] Loaded {len(messages)} messages for session {session_id}")
            return messages

    except Exception as e:
        logger.warning(f"[Conversation] Failed to load recent messages: {str(e)}")
        return []


def clear_conversation_history(session_id: str, user_id: Optional[str] = None) -> bool:
    """
    Clear conversation history for a session.

    Args:
        session_id: Session identifier
        user_id: Optional user identifier

    Returns:
        True if successful, False otherwise
    """
    try:
        with DatabaseManager() as db:
            query = db.query(ConversationHistory).filter(
                ConversationHistory.session_id == session_id
            )

            if user_id:
                query = query.filter(ConversationHistory.user_id == user_id)

            count = query.delete()
            db.commit()

            logger.info(f"[Conversation] Cleared {count} messages for session {session_id}")
            return True

    except Exception as e:
        logger.error(f"[Conversation] Failed to clear history: {str(e)}")
        return False


def get_user_sessions(user_id: str, limit: int = 20) -> List[dict]:
    """
    Retrieve distinct chat sessions for a user, most recent first.

    Args:
        user_id: User identifier
        limit: Maximum number of sessions to retrieve

    Returns:
        List of session summaries sorted by most recent first
        Each item is a dict with keys: session_id, label (first message, truncated), last_message_at
    """
    try:
        from sqlalchemy import func

        with DatabaseManager() as db:
            # Group by session_id and get the first message (for label) and last message timestamp
            subq = (
                db.query(
                    ConversationHistory.session_id,
                    func.min(ConversationHistory.created_at).label("first_at"),
                    func.max(ConversationHistory.created_at).label("last_at"),
                )
                .filter(ConversationHistory.user_id == user_id)
                .group_by(ConversationHistory.session_id)
                .order_by(func.max(ConversationHistory.created_at).desc())
                .limit(limit)
                .subquery()
            )

            # Join back to get the first message text
            rows = (
                db.query(ConversationHistory, subq.c.last_at)
                .join(
                    subq,
                    (ConversationHistory.session_id == subq.c.session_id)
                    & (ConversationHistory.created_at == subq.c.first_at),
                )
                .all()
            )

            sessions = []
            for record, last_at in rows:
                # Truncate first message to 40 chars as label
                label = record.user_message
                if len(label) > 40:
                    label = label[:37] + "…"

                sessions.append({
                    "session_id": record.session_id,
                    "label": label,
                    "last_message_at": last_at.isoformat(),
                })

            logger.info(f"[Conversation] Retrieved {len(sessions)} sessions for user {user_id}")
            return sessions

    except Exception as e:
        logger.error(f"[Conversation] Failed to retrieve user sessions: {str(e)}")
        return []
