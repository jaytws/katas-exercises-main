"""RAG ingestion pipeline: load and index markdown documents.

One-time pipeline to ingest travel guides into RAG.
"""

import logging
import hashlib
from pathlib import Path
from typing import Optional
from sqlalchemy.orm import Session
from .models import RagDocument, RagChunk, RagEmbeddingMetadata
from .chunker import chunk_markdown
from .embeddings import embed_texts, EMBEDDING_MODEL_NAME, EMBEDDING_DIMENSION

logger = logging.getLogger(__name__)

# ===== Ingestion Configuration =====
DEFAULT_CORPUS_VERSION = "v1"
DEFAULT_DATA_PATH = Path(__file__).parent / "data/guides"


def compute_checksum(file_path: Path) -> str:
    """Compute SHA256 checksum of a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def ingest_markdown_file(
    file_path: Path,
    session: Session,
    corpus_version: str = DEFAULT_CORPUS_VERSION,
    skip_if_exists: bool = True,
) -> Optional[RagDocument]:
    """
    Ingest a single markdown file into RAG.

    Args:
        file_path: Path to markdown file
        session: SQLAlchemy session
        corpus_version: Version identifier (e.g., "v1")
        skip_if_exists: Skip if already ingested with same checksum

    Returns:
        RagDocument record or None if skipped
    """
    logger.info(f"[Ingestion] Processing: {file_path}")

    try:
        # Read file
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        checksum = compute_checksum(file_path)
        title = file_path.stem.replace("_", " ").title()
        doc_path = str(file_path.relative_to(DEFAULT_DATA_PATH.parent))

        # Check if already ingested with same checksum
        existing = session.query(RagDocument).filter(
            RagDocument.path == doc_path,
            RagDocument.checksum == checksum,
        ).first()

        if existing and skip_if_exists:
            logger.info(f"[Ingestion] Skipping {file_path} (already ingested with same content)")
            return existing

        # If path exists but checksum differs, delete old chunks and update doc
        existing_by_path = session.query(RagDocument).filter(
            RagDocument.path == doc_path
        ).first()

        if existing_by_path:
            logger.info(f"[Ingestion] Document exists with different content, re-ingesting...")
            # Delete old chunks for this document
            session.query(RagChunk).filter(
                RagChunk.document_id == existing_by_path.id
            ).delete()
            # Delete old document
            session.delete(existing_by_path)
            session.commit()
            logger.info(f"[Ingestion] Cleaned up old document and chunks")

        # Create document record
        doc = RagDocument(
            path=doc_path,
            title=title,
            checksum=checksum,
            corpus_version=corpus_version,
        )
        session.add(doc)
        session.flush()  # Get doc.id
        logger.info(f"[Ingestion] Created document record: {doc.id}")

        # Chunk markdown
        chunks = chunk_markdown(content)
        logger.info(f"[Ingestion] Generated {len(chunks)} chunks")

        # Embed chunks
        chunk_texts = [c["content"] for c in chunks]
        embeddings = embed_texts(chunk_texts)
        logger.info(f"[Ingestion] Embedded {len(embeddings)} chunks")

        # Create chunk records
        for i, (chunk_data, embedding) in enumerate(zip(chunks, embeddings)):
            rag_chunk = RagChunk(
                document_id=doc.id,
                content=chunk_data["content"],
                embedding=embedding,
                chunk_index=i,
                source_section=chunk_data.get("source_section"),
                chunk_metadata=chunk_data.get("metadata", {}),
                corpus_version=corpus_version,
            )
            session.add(rag_chunk)

        session.commit()
        logger.info(f"[Ingestion] Successfully ingested {file_path}")
        return doc

    except Exception as e:
        session.rollback()
        logger.error(f"[Ingestion] Failed to ingest {file_path}: {str(e)}")
        raise


def ingest_corpus(
    data_path: Path = DEFAULT_DATA_PATH,
    session: Optional[Session] = None,
    corpus_version: str = DEFAULT_CORPUS_VERSION,
    skip_if_exists: bool = True,
) -> list[RagDocument]:
    """
    Ingest all markdown files from a directory.

    Args:
        data_path: Directory containing markdown files
        session: SQLAlchemy session (create if None)
        corpus_version: Version identifier
        skip_if_exists: Skip already ingested files

    Returns:
        List of RagDocument records
    """
    logger.info(f"[Ingestion] Starting corpus ingestion from {data_path}")

    # Import here to avoid circular dependency
    from ..db import get_session

    if session is None:
        session = get_session()

    documents = []

    try:
        # Find all markdown files
        md_files = sorted(data_path.glob("**/*.md"))
        logger.info(f"[Ingestion] Found {len(md_files)} markdown files")

        if not md_files:
            logger.warning(f"[Ingestion] No markdown files found in {data_path}")
            return documents

        # Record embedding metadata once per corpus version
        existing_metadata = session.query(RagEmbeddingMetadata).filter(
            RagEmbeddingMetadata.corpus_version == corpus_version
        ).first()

        if not existing_metadata:
            metadata = RagEmbeddingMetadata(
                embedding_model=EMBEDDING_MODEL_NAME,
                embedding_dimension=EMBEDDING_DIMENSION,
                corpus_version=corpus_version,
            )
            session.add(metadata)
            session.commit()
            logger.info(f"[Ingestion] Recorded embedding metadata for {corpus_version}")

        # Ingest each file
        for file_path in md_files:
            try:
                doc = ingest_markdown_file(
                    file_path,
                    session,
                    corpus_version,
                    skip_if_exists,
                )
                if doc:
                    documents.append(doc)
            except Exception as e:
                logger.error(f"[Ingestion] Skipping {file_path}: {str(e)}")
                continue

        logger.info(f"[Ingestion] Corpus ingestion complete. {len(documents)} documents processed.")
        return documents

    except Exception as e:
        logger.error(f"[Ingestion] Corpus ingestion failed: {str(e)}")
        raise
    finally:
        session.close()


async def ingest_corpus_async(
    data_path: Path = DEFAULT_DATA_PATH,
    corpus_version: str = DEFAULT_CORPUS_VERSION,
) -> list[RagDocument]:
    """
    Async wrapper for corpus ingestion.

    Args:
        data_path: Directory containing markdown files
        corpus_version: Version identifier

    Returns:
        List of RagDocument records
    """
    # For now, call sync function
    # Can be made truly async with async SQLAlchemy later
    return ingest_corpus(data_path, None, corpus_version)
