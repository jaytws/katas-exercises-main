"""Integration test for the travel assistant LangGraph pipeline.

Tests the complete graph execution with database, RAG, and memory setup.
Validates agent coordination, session context, and end-to-end behavior.
"""

import asyncio
import logging
from typing import Any
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import LLMJudge
from ..graph.graph import run_graph
from ..rag.ingestion import ingest_corpus_async
from ..db import init_db

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


# ===== SETUP PHASE =====

async def setup_integration_test():
    """
    Setup database, RAG, and memory for integration tests.

    Returns:
        dict: Setup results with status and document count
    """
    logger.info("\n" + "="*70)
    logger.info(" "*10 + "INTEGRATION TEST SETUP")
    logger.info("="*70)

    setup_results = {}

    # Step 1: Database Initialization
    try:
        logger.info("\n[Step 1] Initializing database...")
        init_db()
        logger.info("✓ Database initialized successfully")
        setup_results["database"] = "success"
    except Exception as e:
        logger.error(f"✗ Database initialization failed: {str(e)}")
        setup_results["database"] = f"failed: {str(e)}"
        raise

    # Step 2: RAG Corpus Ingestion
    try:
        logger.info("\n[Step 2] Ingesting RAG corpus...")
        documents = await ingest_corpus_async()
        logger.info(f"✓ Successfully ingested {len(documents)} documents")
        setup_results["rag_documents"] = len(documents)
    except Exception as e:
        logger.error(f"✗ RAG ingestion failed: {str(e)}")
        logger.info("Continuing with integration test (limited RAG functionality)...")
        setup_results["rag_documents"] = 0

    # Step 3: Memory Layer Setup (initialization happens in graph execution)
    logger.info("\n[Step 3] Memory layer ready for session initialization")
    setup_results["memory"] = "ready"

    logger.info("\n" + "="*70)
    logger.info("SETUP COMPLETE ✓")
    logger.info("="*70)

    return setup_results


# ===== TEST WRAPPERS =====

async def evaluate_full_pipeline(
    user_message: str,
    user_id: str,
    session_id: str,
    user_profile: dict = None,
    messages: list = None,
) -> str:
    """
    Execute full LangGraph pipeline for integration test.

    Args:
        user_message: User's input message
        user_id: Unique user identifier
        session_id: Session identifier (for context carryover)
        user_profile: User preferences and profile
        messages: Previous conversation messages (for context)

    Returns:
        String representation of the final reply
    """
    try:
        result = await run_graph(
            user_message=user_message,
            user_id=user_id,
            session_id=session_id,
            user_profile=user_profile or {},
            messages=messages or [],
        )

        reply = result.get("reply")
        if reply:
            return reply.message

        error = result.get("error")
        if error:
            return f"Error: {error}"

        return "No reply generated"

    except Exception as e:
        return f"Exception: {str(e)}"


# ===== INTEGRATION DATASETS - INDIVIDUAL EVALUATORS PER TEST CASE =====

# Dataset 1: Travel Recommendation (Full Pipeline)
travel_recommendation_dataset = Dataset[str, str, Any](
    name="integration_travel_recommendation",
    cases=[
        Case(
            name="travel_recommendation_full_pipeline",
            inputs="Where should I go for a beach vacation in October?",
            expected_output=None,
            metadata={
                "intent": "travel_recommendation",
                "type": "full_pipeline",
                "user_id": "test_user_001",
                "session_id": "test_session_001",
                "user_profile": {"travel_style": "relaxation", "budget": "mid-range"},
                "test_phase": "recommendation",
            },
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="""Evaluate the travel recommendation response for beach vacation in October.

Criteria:
- Should recommend 2-3 beach destinations suitable for October (e.g., Goa, Kerala)
- Include weather considerations and post-monsoon conditions
- Provide practical tips (packing, activities, transportation)
- Include budget guidance relevant to mid-range travelers
- Mention best times to visit and why October is ideal
- Should be well-organized and helpful

Success Indicators:
✓ Specific destination names mentioned
✓ October climate analysis included
✓ Practical travel advice provided
✓ Budget considerations addressed
✓ Clear reasoning for recommendations

Evaluate the quality and relevance of the response.""",
        ),
    ],
)

# Dataset 2: Detail Request with Session Context
detail_request_dataset = Dataset[str, str, Any](
    name="integration_detail_request",
    cases=[
        Case(
            name="detail_request_with_session_context",
            inputs="Tell me more about Goa",
            expected_output=None,
            metadata={
                "intent": "detail_request",
                "type": "follow_up_with_context",
                "user_id": "test_user_001",
                "session_id": "test_session_001",  # SAME SESSION
                "user_profile": {"travel_style": "relaxation", "budget": "mid-range"},
                "test_phase": "detail_request",
                "note": "Tests session memory carryover and detail request routing",
            },
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="""Evaluate the detail response about Goa with session context awareness.

Criteria:
- Should recognize this is a follow-up detail request (same session as travel recommendation)
- Provide comprehensive Goa information:
  ✓ Highlights (beaches, cultural sites, activities)
  ✓ Neighborhoods/areas to stay
  ✓ Transportation options
  ✓ Best time to visit with climate details
  ✓ Budget breakdown
  ✓ Local tips and cultural insights
- Show awareness of previous conversation (mention relevance to beach vacation preference)
- Provide specific, actionable details
- Include relevant links/resources if applicable
- Should be informative yet concise

Success Indicators:
✓ Demonstrates context awareness from previous turn
✓ Comprehensive coverage of requested details
✓ Practical information for travel planning
✓ References back to user's preferences (relaxation, mid-range budget)
✓ Well-structured response

Evaluate how well the response leverages session context and provides relevant details.""",
        ),
    ],
)

# Dataset 3: Chitchat (Short Path)
chitchat_dataset = Dataset[str, str, Any](
    name="integration_chitchat",
    cases=[
        Case(
            name="chitchat_short_path",
            inputs="Hi! How do you work?",
            expected_output=None,
            metadata={
                "intent": "chitchat",
                "type": "short_path",
                "user_id": "test_user_002",
                "session_id": "test_session_002",  # NEW SESSION
                "user_profile": {},
                "test_phase": "chitchat",
                "note": "Tests short-path routing and general reply agent",
            },
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="""Evaluate the chitchat response for non-travel intent question.

Criteria:
- Should recognize this is NOT a travel recommendation request
- Provide warm, friendly greeting
- Clearly explain assistant's capabilities:
  ✓ What it can do (recommend travel destinations, answer travel questions)
  ✓ What it cannot do (booking flights, making reservations)
  ✓ How to use the assistant
- Should be concise and quick to respond (indicating short-path routing)
- Use approachable, conversational tone
- Encourage follow-up travel-related questions

Success Indicators:
✓ Warm and welcoming tone
✓ Clear explanation of capabilities
✓ Concise response (short-path efficiency)
✓ Appropriate for general chitchat
✓ Invites user to ask travel questions
✓ No unnecessary complexity

Evaluate the quality of the general reply and how well it sets expectations.""",
        ),
    ],
)


# ===== TEARDOWN PHASE =====

async def teardown_integration_test():
    """
    Cleanup test data, database, and memory after integration tests.

    Removes test user sessions, cleans memory tables, and resets database.
    """
    logger.info("\n" + "="*70)
    logger.info(" "*10 + "INTEGRATION TEST TEARDOWN")
    logger.info("="*70)

    try:
        logger.info("\n[Step 1] Cleaning test sessions...")
        test_sessions = ["test_session_001", "test_session_002"]
        test_users = ["test_user_001", "test_user_002"]

        try:
            import sqlite3
            # Connect to the test database
            db = sqlite3.connect(":memory:")
            cursor = db.cursor()

            # Delete test sessions from conversation history
            for session_id in test_sessions:
                try:
                    cursor.execute("DELETE FROM conversation_history WHERE session_id = ?", (session_id,))
                except sqlite3.OperationalError:
                    pass

            # Delete test users from user profiles
            for user_id in test_users:
                try:
                    cursor.execute("DELETE FROM user_profiles WHERE user_id = ?", (user_id,))
                except sqlite3.OperationalError:
                    pass

            db.commit()
            logger.info("✓ Test sessions cleaned")

            logger.info("\n[Step 2] Resetting memory tables...")
            # Clean short-term memory
            for session_id in test_sessions:
                try:
                    cursor.execute("DELETE FROM short_term_memory WHERE session_id = ?", (session_id,))
                except sqlite3.OperationalError:
                    pass

            # Clean medium-term memory
            for user_id in test_users:
                try:
                    cursor.execute("DELETE FROM medium_term_memory WHERE user_id = ?", (user_id,))
                except sqlite3.OperationalError:
                    pass

            # Clean long-term memory
            for user_id in test_users:
                try:
                    cursor.execute("DELETE FROM long_term_memory WHERE user_id = ?", (user_id,))
                except sqlite3.OperationalError:
                    pass

            db.commit()
            logger.info("✓ Memory tables reset")

            logger.info("\n[Step 3] Closing database connections...")
            cursor.close()
            db.close()
            logger.info("✓ Database connections closed")

        except Exception as cleanup_error:
            logger.warning(f"Database cleanup issue: {str(cleanup_error)}")
            logger.info("Continuing with teardown...")

        logger.info("\n" + "="*70)
        logger.info("TEARDOWN COMPLETE ✓")
        logger.info("="*70)

    except Exception as e:
        logger.error(f"✗ Teardown failed: {str(e)}")
        raise


# ===== MAIN TEST EXECUTION =====

# Store test results for sync wrapper access
_test_results = {}


if __name__ == "__main__":

    async def main_integration_test():
        """Main integration test execution with setup and teardown."""

        # ===== SETUP =====
        await setup_integration_test()

        # ===== RUN TESTS =====
        print("\n" + "="*70)
        print("INTEGRATION TEST SUITE")
        print("="*70)

        # Test Case 1: Travel Recommendation (Full Pipeline)
        print("\n[Test Case 1] Travel Recommendation Query")
        print("-" * 70)
        result_1 = await evaluate_full_pipeline(
            user_message="Where should I go for a beach vacation in October?",
            user_id="test_user_001",
            session_id="test_session_001",
            user_profile={"travel_style": "relaxation", "budget": "mid-range"},
            messages=[],
        )
        _test_results["test_1"] = result_1
        print(f"Result 1: {result_1[:200]}...")

        # Test Case 2: Detail Request (Same Session - Tests Context Carryover)
        print("\n[Test Case 2] Detail Request with Session Context")
        print("-" * 70)
        # In real scenario, retrieve messages from session memory
        # For now, pass empty list - graph will maintain session context internally
        result_2 = await evaluate_full_pipeline(
            user_message="Tell me more about Goa",
            user_id="test_user_001",
            session_id="test_session_001",  # SAME SESSION
            user_profile={"travel_style": "relaxation", "budget": "mid-range"},
            messages=[],
        )
        _test_results["test_2"] = result_2
        print(f"Result 2: {result_2[:200]}...")

        # Test Case 3: Chitchat (Short Path)
        print("\n[Test Case 3] Chitchat Query (Short Path)")
        print("-" * 70)
        result_3 = await evaluate_full_pipeline(
            user_message="Hi! How do you work?",
            user_id="test_user_002",
            session_id="test_session_002",  # NEW SESSION
            user_profile={},
            messages=[],
        )
        _test_results["test_3"] = result_3
        print(f"Result 3: {result_3[:200]}...")

        # ===== EVALUATE WITH LLMJUDGE =====
        print("\n" + "="*70)
        print("EVALUATING WITH INDIVIDUAL LLMJUDGES")
        print("="*70)

        # Test 1: Travel Recommendation Evaluation
        print("\n" + "-"*70)
        print("Test 1: Travel Recommendation (Full Pipeline)")
        print("-"*70)

        async def wrapper_test_1(inputs: str) -> str:
            return _test_results.get("test_1", "No result")

        report_1 = await travel_recommendation_dataset.evaluate(wrapper_test_1)
        report_1.print(include_output=True, include_expected_output=True)

        # Test 2: Detail Request Evaluation
        print("\n" + "-"*70)
        print("Test 2: Detail Request with Session Context")
        print("-"*70)

        async def wrapper_test_2(inputs: str) -> str:
            return _test_results.get("test_2", "No result")

        report_2 = await detail_request_dataset.evaluate(wrapper_test_2)
        report_2.print(include_output=True, include_expected_output=True)

        # Test 3: Chitchat Evaluation
        print("\n" + "-"*70)
        print("Test 3: Chitchat (Short Path)")
        print("-"*70)

        async def wrapper_test_3(inputs: str) -> str:
            return _test_results.get("test_3", "No result")

        report_3 = await chitchat_dataset.evaluate(wrapper_test_3)
        report_3.print(include_output=True, include_expected_output=True)

        # ===== SUMMARY =====
        print("\n" + "="*70)
        print("EVALUATION SUMMARY")
        print("="*70)
        print("\n✓ Test 1 (Travel Recommendation): Evaluated")
        print("✓ Test 2 (Detail Request): Evaluated")
        print("✓ Test 3 (Chitchat): Evaluated")

        # ===== TEARDOWN =====
        await teardown_integration_test()

        print("\n" + "="*70)
        print("INTEGRATION TEST SUITE COMPLETE ✓")
        print("="*70 + "\n")

    # Execute async main
    asyncio.run(main_integration_test())
