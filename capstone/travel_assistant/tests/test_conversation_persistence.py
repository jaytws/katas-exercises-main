"""Test conversation persistence - verify messages save/load correctly.

Tests the complete conversation history flow:
1. Messages saved to DB after each graph turn
2. Messages loaded from DB for UI display
3. Auto-loading in node_hydrate when no messages provided
4. Multi-turn conversation context preservation
"""

import asyncio
import pytest
from datetime import datetime
from travel_assistant.db import DatabaseManager, init_db
from travel_assistant.rag.models import ConversationHistory
from travel_assistant.conversation import (
    get_conversation_history,
    get_recent_messages_for_graph,
    clear_conversation_history,
)
from travel_assistant.graph.graph import run_graph


# ===== Test Fixtures =====

@pytest.fixture(scope="function")
def setup_test_db():
    """Initialize test database and clean up after."""
    # Initialize database
    init_db()

    yield

    # Cleanup: Clear test data
    clear_conversation_history("test_session_persistence")


@pytest.fixture
def test_session():
    """Test session parameters."""
    return {
        "session_id": "test_session_persistence",
        "user_id": "test_user_persistence",
        "user_profile": {"travel_style": "relaxation", "budget": "mid-range"},
    }


# ===== Unit Tests =====

class TestConversationHistoryModel:
    """Test ConversationHistory database model."""

    def test_save_conversation_turn(self, setup_test_db, test_session):
        """Test saving a single conversation turn to database."""
        with DatabaseManager() as db:
            # Create a conversation record
            record = ConversationHistory(
                session_id=test_session["session_id"],
                user_id=test_session["user_id"],
                user_message="Where should I go for a beach vacation?",
                assistant_reply="I recommend Goa and Kerala for beach vacations.",
                reply_metadata={
                    "routing_decision": "multi-agent",
                    "agents_used": ["suggester", "weather", "narrator"],
                    "rag_used": True,
                },
            )

            db.add(record)
            db.commit()

            # Verify record was saved
            assert record.id is not None
            assert record.created_at is not None
            assert isinstance(record.created_at, datetime)

    def test_retrieve_conversation_turn(self, setup_test_db, test_session):
        """Test retrieving a saved conversation turn."""
        user_msg = "Where should I go?"
        assistant_reply = "I recommend Goa."

        # Save
        with DatabaseManager() as db:
            record = ConversationHistory(
                session_id=test_session["session_id"],
                user_id=test_session["user_id"],
                user_message=user_msg,
                assistant_reply=assistant_reply,
            )
            db.add(record)
            db.commit()
            record_id = record.id

        # Retrieve
        with DatabaseManager() as db:
            retrieved = db.query(ConversationHistory).filter_by(id=record_id).first()
            assert retrieved is not None
            assert retrieved.user_message == user_msg
            assert retrieved.assistant_reply == assistant_reply
            assert retrieved.session_id == test_session["session_id"]

    def test_metadata_preservation(self, setup_test_db, test_session):
        """Test that metadata JSON is correctly stored and retrieved."""
        metadata = {
            "routing_decision": "multi-agent",
            "agents_used": ["suggester", "weather", "critic", "narrator"],
            "rag_used": True,
            "memory_retrieved": 2,
        }

        with DatabaseManager() as db:
            record = ConversationHistory(
                session_id=test_session["session_id"],
                user_id=test_session["user_id"],
                user_message="Test message",
                assistant_reply="Test reply",
                reply_metadata=metadata,
            )
            db.add(record)
            db.commit()
            record_id = record.id

        # Verify metadata was preserved
        with DatabaseManager() as db:
            retrieved = db.query(ConversationHistory).filter_by(id=record_id).first()
            assert retrieved.reply_metadata == metadata
            assert retrieved.reply_metadata["agents_used"] == ["suggester", "weather", "critic", "narrator"]


class TestConversationUtilityFunctions:
    """Test conversation.py utility functions."""

    def test_get_conversation_history_empty(self, setup_test_db, test_session):
        """Test retrieving history for non-existent session."""
        history = get_conversation_history(
            session_id="non_existent_session",
            user_id=test_session["user_id"],
        )
        assert history == []

    def test_get_conversation_history_single_turn(self, setup_test_db, test_session):
        """Test retrieving history with one saved turn."""
        user_msg = "Where should I go?"
        assistant_reply = "I recommend Goa."

        # Save a turn
        with DatabaseManager() as db:
            record = ConversationHistory(
                session_id=test_session["session_id"],
                user_id=test_session["user_id"],
                user_message=user_msg,
                assistant_reply=assistant_reply,
            )
            db.add(record)
            db.commit()

        # Retrieve and verify
        history = get_conversation_history(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )

        assert len(history) == 1
        assert history[0]["user_message"] == user_msg
        assert history[0]["assistant_reply"] == assistant_reply
        assert "created_at" in history[0]
        assert isinstance(history[0]["created_at"], str)

    def test_get_conversation_history_multiple_turns(self, setup_test_db, test_session):
        """Test retrieving history with multiple conversation turns."""
        turns = [
            ("Where should I go?", "I recommend Goa."),
            ("Tell me more about Goa", "Goa has beautiful beaches..."),
            ("What's the best time to visit?", "October to March is ideal."),
        ]

        # Save multiple turns
        with DatabaseManager() as db:
            for user_msg, assistant_reply in turns:
                record = ConversationHistory(
                    session_id=test_session["session_id"],
                    user_id=test_session["user_id"],
                    user_message=user_msg,
                    assistant_reply=assistant_reply,
                )
                db.add(record)
            db.commit()

        # Retrieve and verify order (oldest first)
        history = get_conversation_history(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )

        assert len(history) == 3
        assert history[0]["user_message"] == turns[0][0]
        assert history[1]["user_message"] == turns[1][0]
        assert history[2]["user_message"] == turns[2][0]

    def test_get_recent_messages_for_graph_empty(self, setup_test_db, test_session):
        """Test loading messages for graph when none exist."""
        messages = get_recent_messages_for_graph(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )
        assert messages == []

    def test_get_recent_messages_for_graph_format(self, setup_test_db, test_session):
        """Test that messages are formatted for LangGraph."""
        user_msg = "Where should I go?"
        assistant_reply = "I recommend Goa."

        with DatabaseManager() as db:
            record = ConversationHistory(
                session_id=test_session["session_id"],
                user_id=test_session["user_id"],
                user_message=user_msg,
                assistant_reply=assistant_reply,
            )
            db.add(record)
            db.commit()

        messages = get_recent_messages_for_graph(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )

        # Should be in LangGraph format
        assert len(messages) == 2
        assert messages[0]["role"] == "user"
        assert messages[0]["content"] == user_msg
        assert messages[1]["role"] == "assistant"
        assert messages[1]["content"] == assistant_reply

    def test_get_recent_messages_limit(self, setup_test_db, test_session):
        """Test that num_turns parameter limits results."""
        # Save 5 turns
        for i in range(5):
            with DatabaseManager() as db:
                record = ConversationHistory(
                    session_id=test_session["session_id"],
                    user_id=test_session["user_id"],
                    user_message=f"Message {i}",
                    assistant_reply=f"Reply {i}",
                )
                db.add(record)
                db.commit()

        # Request only last 2 turns (4 messages: 2 user + 2 assistant)
        messages = get_recent_messages_for_graph(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
            num_turns=2,
        )

        assert len(messages) == 4
        assert messages[0]["content"] == "Message 3"  # Second-to-last turn
        assert messages[2]["content"] == "Message 4"  # Last turn

    def test_clear_conversation_history(self, setup_test_db, test_session):
        """Test clearing conversation history."""
        # Save some turns
        with DatabaseManager() as db:
            for i in range(3):
                record = ConversationHistory(
                    session_id=test_session["session_id"],
                    user_id=test_session["user_id"],
                    user_message=f"Message {i}",
                    assistant_reply=f"Reply {i}",
                )
                db.add(record)
            db.commit()

        # Verify they exist
        history = get_conversation_history(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )
        assert len(history) == 3

        # Clear
        success = clear_conversation_history(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )
        assert success is True

        # Verify cleared
        history = get_conversation_history(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )
        assert len(history) == 0


class TestIntegrationPersistence:
    """Integration tests with actual graph execution."""

    @pytest.mark.asyncio
    @pytest.mark.integration
    @pytest.mark.slow
    async def test_single_turn_persistence(self, setup_test_db, test_session):
        """Test that a single graph turn saves to database."""
        # Execute graph
        result = await run_graph(
            user_message="Where should I go for a beach vacation in October?",
            user_id=test_session["user_id"],
            session_id=test_session["session_id"],
            user_profile=test_session["user_profile"],
            messages=[],
        )

        # Verify result has reply
        assert result.get("reply") is not None
        reply_text = result["reply"].message if hasattr(result["reply"], "message") else str(result["reply"])
        assert len(reply_text) > 0

        # Verify saved to database
        history = get_conversation_history(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )

        assert len(history) == 1
        assert history[0]["user_message"] == "Where should I go for a beach vacation in October?"
        assert len(history[0]["assistant_reply"]) > 0

    @pytest.mark.asyncio
    async def test_multi_turn_persistence(self, setup_test_db, test_session):
        """Test that multiple graph turns accumulate in database."""
        # Turn 1
        result1 = await run_graph(
            user_message="Where should I go for a beach vacation in October?",
            user_id=test_session["user_id"],
            session_id=test_session["session_id"],
            user_profile=test_session["user_profile"],
            messages=[],
        )

        # Turn 2 - Pass accumulated messages
        messages_after_turn1 = result1.get("messages", [])
        result2 = await run_graph(
            user_message="Tell me more about Goa",
            user_id=test_session["user_id"],
            session_id=test_session["session_id"],
            user_profile=test_session["user_profile"],
            messages=messages_after_turn1,
        )

        # Verify both turns saved
        history = get_conversation_history(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )

        assert len(history) == 2
        assert "beach vacation" in history[0]["user_message"].lower()
        assert "goa" in history[1]["user_message"].lower()

    @pytest.mark.asyncio
    async def test_auto_load_in_hydrate(self, setup_test_db, test_session):
        """Test that node_hydrate auto-loads messages when not provided."""
        # Turn 1: Save a message
        result1 = await run_graph(
            user_message="Where should I go for a beach vacation in October?",
            user_id=test_session["user_id"],
            session_id=test_session["session_id"],
            user_profile=test_session["user_profile"],
            messages=[],
        )

        # Turn 2: Don't pass messages - node_hydrate should auto-load
        result2 = await run_graph(
            user_message="Tell me more about Goa",
            user_id=test_session["user_id"],
            session_id=test_session["session_id"],
            user_profile=test_session["user_profile"],
            messages=[],  # Empty - should be auto-loaded by node_hydrate
        )

        # Verify both turns are in database
        history = get_conversation_history(
            session_id=test_session["session_id"],
            user_id=test_session["user_id"],
        )

        assert len(history) == 2
        assert history[0]["user_message"] == "Where should I go for a beach vacation in October?"
        assert history[1]["user_message"] == "Tell me more about Goa"


# ===== Run Tests =====

if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-s",  # Show print statements
    ])
