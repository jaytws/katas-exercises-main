import asyncio
import logging
from .graph.graph import run_graph
from .rag.ingestion import ingest_corpus_async
from .db import init_db

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    """Run a sanity check of the travel assistant graph."""
    # Initialize Database
    logger.info("\n" + "="*70)
    logger.info(" "*15 + "DATABASE INITIALIZATION")
    logger.info("="*70)
    try:
        init_db()
        logger.info("✓ Database initialized successfully")
    except Exception as e:
        logger.error(f"✗ Database initialization failed: {str(e)}")
        raise

    # RAG Ingestion
    logger.info("\n" + "="*70)
    logger.info(" "*15 + "RAG INGESTION")
    logger.info("="*70)

    try:
        documents = await ingest_corpus_async()
        logger.info(f"✓ Successfully ingested {len(documents)} documents")
    except Exception as e:
        logger.error(f"✗ RAG ingestion failed: {str(e)}")
        logger.info("Continuing with graph sanity check...")

    # LangGraph Sanity Check
    logger.info("\n" + "="*70)
    logger.info(" "*15 + "LANGGRAPH SANITY CHECK")
    logger.info("="*70)

    # Test 1: New recommendation request
    logger.info("\n[Test 1] New Travel Recommendation Request")
    logger.info("-" * 70)

    user_message = "Where should I go for a beach vacation in October?"

    result = await run_graph(
        user_message=user_message,
        user_id="test_user_001",
        session_id="test_session_001",
        user_profile={"travel_style": "relaxation", "budget": "mid-range"},
        messages=[],
    )

    print(f"\nQuery: {user_message}")

    reply = result.get("reply")
    if reply:
        print(f"Reply: {reply.message}")


    # Test 2: Detail request (follow-up)
    logger.info("\n[Test 2] Detail Request (Follow-up)")
    logger.info("-" * 70)

    detail_message = "Tell me more about Goa"
    messages_so_far = result.get("messages", [])

    result2 = await run_graph(
        user_message=detail_message,
        user_id="test_user_001",
        session_id="test_session_001",
        user_profile={"travel_style": "relaxation", "budget": "mid-range"},
        messages=messages_so_far,
    )
    print(f"\nQuery: {detail_message}")
    print(f"Error: {result2.get('error')}")
    #
    reply2 = result2.get("reply")
    if reply2:
        print(f"Reply: {reply2.message}")


    # Test 3: Chitchat (short path)
    logger.info("\n[Test 3] Chitchat (Short Path)")
    logger.info("-" * 70)

    chitchat_message = "Hi! How do you work?"

    result3 = await run_graph(
        user_message=chitchat_message,
        user_id="test_user_002",
        session_id="test_session_002",
        user_profile={},
        messages=[],
    )

    print(f"\nQuery: {chitchat_message}")
    print(f"Error: {result3.get('error')}")

    reply3 = result3.get("reply")
    if reply3:
        print(f"Reply: {reply3.message}...")

    logger.info("\n" + "="*70)
    logger.info("SANITY CHECK COMPLETE ✓")
    logger.info("="*70 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
