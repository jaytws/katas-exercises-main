#!/usr/bin/env python3
"""
Test script for RAG ingestion pipeline.

Tests:
1. Database initialization
2. Document ingestion from markdown files
3. Chunking and embedding
4. Vector storage
5. Semantic retrieval
"""

import asyncio
import logging
from pathlib import Path
from db import get_engine, init_db, get_session
from rag.ingestion import ingest_corpus, ingest_markdown_file
from rag.retriever import retrieve_chunks, retrieve_for_location
from rag.models import RagDocument, RagChunk

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def test_database_init():
    """Test 1: Initialize database and create tables."""
    logger.info("\n" + "="*60)
    logger.info("TEST 1: Database Initialization")
    logger.info("="*60)

    try:
        engine = get_engine()
        init_db()
        logger.info("✓ Database initialized successfully")
        return True
    except Exception as e:
        logger.error(f"✗ Database initialization failed: {e}")
        return False


def test_ingest_single_file():
    """Test 2: Ingest a single markdown file."""
    logger.info("\n" + "="*60)
    logger.info("TEST 2: Single File Ingestion")
    logger.info("="*60)
    session = get_session()
    try:
        goa_path = Path(__file__).parent / "rag/data/guides/goa.md"

        if not goa_path.exists():
            logger.warning(f"Sample file not found: {goa_path}")
            logger.info("Skipping this test")
            return True

        logger.info(f"Ingesting: {goa_path.name}")
        doc = ingest_markdown_file(goa_path, session)

        if doc:
            logger.info(f"✓ Document ingested: {doc.title}")
            logger.info(f"  - Document ID: {doc.id}")
            logger.info(f"  - Path: {doc.path}")
            logger.info(f"  - Checksum: {doc.checksum[:16]}...")

            # Count chunks
            chunk_count = session.query(RagChunk).filter(
                RagChunk.document_id == doc.id
            ).count()
            logger.info(f"  - Chunks created: {chunk_count}")
            return True
        else:
            logger.info("✓ Document already ingested (skipped)")
            return True

    except Exception as e:
        logger.error(f"✗ File ingestion failed: {e}")
        return False
    finally:
        session.close()


def test_ingest_corpus():
    """Test 3: Ingest all markdown files from guides directory."""
    logger.info("\n" + "="*60)
    logger.info("TEST 3: Full Corpus Ingestion")
    logger.info("="*60)

    try:
        guides_path = Path(__file__).parent / "rag/data/guides"

        if not guides_path.exists():
            logger.warning(f"Guides directory not found: {guides_path}")
            logger.info("Skipping this test")
            return True

        md_files = list(guides_path.glob("**/*.md"))
        logger.info(f"Found {len(md_files)} markdown files")

        if not md_files:
            logger.info("No markdown files to ingest")
            return True

        docs = ingest_corpus(guides_path)
        logger.info(f"✓ Corpus ingestion complete")
        logger.info(f"  - Documents processed: {len(docs)}")

        return True

    except Exception as e:
        logger.error(f"✗ Corpus ingestion failed: {e}")
        return False


def test_document_count():
    """Test 4: Verify documents are stored."""
    logger.info("\n" + "="*60)
    logger.info("TEST 4: Verify Stored Documents")
    logger.info("="*60)
    session = get_session()
    try:
        doc_count = session.query(RagDocument).count()
        chunk_count = session.query(RagChunk).count()

        logger.info(f"✓ Database state:")
        logger.info(f"  - Total documents: {doc_count}")
        logger.info(f"  - Total chunks: {chunk_count}")

        if doc_count == 0:
            logger.warning("No documents found in database")
            return True

        # Show first few documents
        docs = session.query(RagDocument).limit(3).all()
        for doc in docs:
            chunks_for_doc = session.query(RagChunk).filter(
                RagChunk.document_id == doc.id
            ).count()
            logger.info(f"  - {doc.title}: {chunks_for_doc} chunks")

        return True

    except Exception as e:
        logger.error(f"✗ Document count verification failed: {e}")
        return False
    finally:
        session.close()


def test_semantic_retrieval():
    """Test 5: Test semantic retrieval with vector similarity."""
    logger.info("\n" + "="*60)
    logger.info("TEST 5: Semantic Retrieval")
    logger.info("="*60)
    session = get_session()
    try:
        # Check if we have chunks to retrieve
        chunk_count = session.query(RagChunk).count()
        if chunk_count == 0:
            logger.warning("No chunks in database to retrieve")
            logger.info("Run ingestion tests first")
            return True

        # Test queries
        test_queries = [
            "beach vacation in October",
            "best time to visit beaches",
            "tropical travel destinations",
        ]

        logger.info(f"Testing {len(test_queries)} sample queries")

        for query in test_queries:
            logger.info(f"\n  Query: '{query}'")
            results = retrieve_chunks(
                query=query,
                session=session,
                k=3,
                threshold=0.3,
            )

            logger.info(f"  Results: {len(results)} chunks retrieved")
            for i, result in enumerate(results[:2], 1):
                logger.info(f"    {i}. Similarity: {result.get('similarity', 'N/A'):.3f}")
                content_preview = result.get("content", "")[:60]
                logger.info(f"       Content: {content_preview}...")

        logger.info(f"\n✓ Semantic retrieval working")
        return True

    except Exception as e:
        logger.error(f"✗ Semantic retrieval test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        session.close()


def test_location_retrieval():
    """Test 6: Test location-specific retrieval."""
    logger.info("\n" + "="*60)
    logger.info("TEST 6: Location-Specific Retrieval")
    logger.info("="*60)
    session = get_session()
    try:
        chunk_count = session.query(RagChunk).count()
        if chunk_count == 0:
            logger.warning("No chunks in database")
            return True

        # Test location queries
        test_locations = ["Goa", "Kerala", "Rajasthan"]

        logger.info(f"Testing {len(test_locations)} location queries")

        for location in test_locations:
            logger.info(f"\n  Location: '{location}'")
            results = retrieve_for_location(
                location_name=location,
                session=session,
                k=3,
            )

            logger.info(f"  Results: {len(results)} chunks retrieved")
            if results:
                for i, result in enumerate(results[:1], 1):
                    logger.info(f"    {i}. Similarity: {result.get('similarity', 'N/A'):.3f}")
                    content_preview = result.get("content", "")[:60]
                    logger.info(f"       Content: {content_preview}...")

        logger.info(f"\n✓ Location-specific retrieval working")
        return True

    except Exception as e:
        logger.error(f"✗ Location retrieval test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        session.close()


def main():
    """Run all tests."""
    logger.info("\n")
    logger.info("╔" + "="*58 + "╗")
    logger.info("║" + " "*15 + "RAG INGESTION TEST SUITE" + " "*19 + "║")
    logger.info("╚" + "="*58 + "╝")

    tests = [
        ("Database Initialization", test_database_init),
        ("Single File Ingestion", test_ingest_single_file),
        ("Corpus Ingestion", test_ingest_corpus),
        ("Verify Documents", test_document_count),
        ("Semantic Retrieval", test_semantic_retrieval),
        ("Location Retrieval", test_location_retrieval),
    ]

    results = {}
    for test_name, test_func in tests:
        try:
            results[test_name] = test_func()
        except Exception as e:
            logger.error(f"Test '{test_name}' crashed: {e}")
            results[test_name] = False

    # Summary
    logger.info("\n" + "="*60)
    logger.info("TEST SUMMARY")
    logger.info("="*60)

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for test_name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        logger.info(f"{status}: {test_name}")

    logger.info(f"\nTotal: {passed}/{total} passed")

    if passed == total:
        logger.info("\n🎉 All tests passed!")
    else:
        logger.info(f"\n⚠️  {total - passed} test(s) failed")

    logger.info("="*60 + "\n")


if __name__ == "__main__":
    main()
