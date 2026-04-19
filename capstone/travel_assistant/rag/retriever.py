"""RAG retriever: vector similarity search.

Supports PostgreSQL (pgvector) and SQLite (in-memory similarity).
"""

import logging
import numpy as np
from typing import Optional
from sqlalchemy.orm import Session
from .models import RagChunk
from .embeddings import embed_text

logger = logging.getLogger(__name__)

# ===== Retrieval Configuration =====
DEFAULT_K = 5  # Return top 5 chunks by default
SIMILARITY_THRESHOLD = 0.3  # Cosine similarity threshold (0-1)


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """
    Compute cosine similarity between two vectors.

    Args:
        vec_a: First vector
        vec_b: Second vector

    Returns:
        Cosine similarity score (0-1)
    """
    try:
        arr_a = np.array(vec_a, dtype=np.float32)
        arr_b = np.array(vec_b, dtype=np.float32)

        # Cosine similarity = dot(a, b) / (norm(a) * norm(b))
        dot_product = np.dot(arr_a, arr_b)
        norm_a = np.linalg.norm(arr_a)
        norm_b = np.linalg.norm(arr_b)

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return float(dot_product / (norm_a * norm_b))
    except Exception as e:
        logger.error(f"[Retriever] Similarity calculation failed: {e}")
        return 0.0


def retrieve_chunks(
    query: str,
    session: Session,
    k: int = DEFAULT_K,
    threshold: float = SIMILARITY_THRESHOLD,
    corpus_version: Optional[str] = None,
    metadata_filter: Optional[dict] = None,
) -> list[dict]:
    """
    Retrieve semantically relevant RAG chunks.

    Args:
        query: User query to embed and search
        session: SQLAlchemy session
        k: Number of top chunks to return
        threshold: Minimum similarity score (0-1)
        corpus_version: Filter by corpus version (e.g., "v1")
        metadata_filter: Optional metadata filters (e.g., {"region": "Goa"})

    Returns:
        List of chunks with metadata
        Format: [{"chunk_id": int, "content": str, "similarity": float, ...}, ...]
    """
    logger.info(f"[Retriever] Searching for: {query[:100]}...")

    try:
        # Embed the query
        query_embedding = embed_text(query)
        logger.debug(f"[Retriever] Query embedded (dimension: {len(query_embedding)})")

        # Build query with similarity search
        query_obj = session.query(RagChunk).filter(
            RagChunk.corpus_version == (corpus_version or "v1")
        )

        # Fetch all chunks (SQLite doesn't support native vector ops)
        all_chunks = query_obj.all()
        logger.debug(f"[Retriever] Fetched {len(all_chunks)} chunks from database")

        # Calculate similarity for each chunk (in-memory)
        chunk_similarities = []
        for chunk in all_chunks:
            # Convert embedding to list if it's stored as vector
            chunk_embedding = chunk.embedding
            if isinstance(chunk_embedding, str):
                # Parse string representation if needed
                chunk_embedding = eval(chunk_embedding)
            elif hasattr(chunk_embedding, 'tolist'):
                # Handle numpy arrays
                chunk_embedding = chunk_embedding.tolist()

            similarity = cosine_similarity(query_embedding, chunk_embedding)

            if similarity >= threshold:
                chunk_similarities.append((chunk, similarity))

        # Sort by similarity (descending) and get top k
        chunk_similarities.sort(key=lambda x: x[1], reverse=True)
        top_chunks = chunk_similarities[:k]

        logger.info(f"[Retriever] Found {len(top_chunks)} relevant chunks above threshold {threshold}")

        # Format results
        chunks = []
        for chunk, similarity in top_chunks:
            chunks.append({
                "chunk_id": chunk.id,
                "content": chunk.content,
                "source_section": chunk.source_section,
                "similarity": similarity,
                "metadata": chunk.chunk_metadata,
                "document_id": chunk.document_id,
                "corpus_version": chunk.corpus_version,
            })

        logger.info(f"[Retriever] Returned {len(chunks)} chunks")

        return chunks

    except Exception as e:
        logger.error(f"[Retriever] Retrieval failed: {str(e)}")
        raise


def retrieve_for_location(
    location_name: str,
    session: Session,
    k: int = DEFAULT_K,
) -> list[dict]:
    """
    Retrieve guides specifically for a location.

    Args:
        location_name: Location to search for (e.g., "Goa", "Munnar")
        session: SQLAlchemy session
        k: Number of top chunks to return

    Returns:
        List of location-specific chunks
    """
    logger.info(f"[Retriever] Retrieving guide for: {location_name}")

    try:
        # Search for location name in content
        chunks = retrieve_chunks(
            query=location_name,
            session=session,
            k=k,
            metadata_filter=None,  # Could filter by region if metadata available
        )

        # Optionally re-rank by relevance to location
        return chunks

    except Exception as e:
        logger.error(f"[Retriever] Location retrieval failed: {str(e)}")
        raise


def hybrid_search(
    query: str,
    session: Session,
    k: int = DEFAULT_K,
    use_keyword: bool = False,
) -> list[dict]:
    """
    Hybrid search: semantic + keyword matching (optional for v1+).

    Args:
        query: User query
        session: SQLAlchemy session
        k: Top k results
        use_keyword: If True, also use keyword search (requires tsvector setup)

    Returns:
        Hybrid search results
    """
    logger.info(f"[Retriever] Hybrid search: {query}")

    # For v1: just use semantic search
    # Future enhancement: add keyword search with Postgres tsvector + RRF
    return retrieve_chunks(query, session, k)


async def retrieve_for_agents(
    query: str,
    session: Session,
    k: int = DEFAULT_K,
) -> list[dict]:
    """
    Async wrapper for retrieval (for graph nodes).

    Args:
        query: User query
        session: SQLAlchemy session
        k: Top k results

    Returns:
        List of chunks
    """
    # For now, call sync function
    # Can be made truly async with async SQLAlchemy later
    return retrieve_chunks(query, session, k)
