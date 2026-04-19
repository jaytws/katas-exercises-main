"""Database connection and session management.

Handles SQLAlchemy setup for PostgreSQL with pgvector extension.
RAG vectors and user memory managed separately (Mem0 for memory).
"""

import logging
import os
from typing import Optional
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, Session
from travel_assistant.rag.models import Base as RagBase

logger = logging.getLogger(__name__)

# ===== Database Configuration =====
# SQLite for local development; can be changed to PostgreSQL for production
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///travel_assistant.db",  # Local SQLite
    # "postgresql://user:password@localhost:5432/travel_assistant",  # PostgreSQL
)

# Connection pool settings
POOL_SIZE = 10
POOL_RECYCLE = 3600
POOL_PRE_PING = True


def get_engine():
    """Create and return SQLAlchemy engine."""
    logger.info(f"[Database] Connecting to: {DATABASE_URL}")

    engine = create_engine(
        DATABASE_URL,
        pool_size=POOL_SIZE,
        max_overflow=20,
        pool_recycle=POOL_RECYCLE,
        pool_pre_ping=POOL_PRE_PING,
        echo=False,  # Set to True for SQL query logging
    )

    # Enable pgvector extension (for PostgreSQL only)
    @event.listens_for(engine, "connect")
    def on_connect(dbapi_conn, connection_record):
        if "postgresql" in DATABASE_URL:
            try:
                dbapi_conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
                logger.info("[Database] pgvector extension enabled")
            except Exception as e:
                logger.warning(f"[Database] pgvector extension setup: {str(e)}")

    return engine


def init_db():
    """Initialize database: create RAG tables and conversation history.

    Creates:
    - RAG tables: rag_documents, rag_chunks, rag_embedding_metadata
    - Conversation history table: conversation_history (for UI and session management)
    """
    engine = get_engine()
    logger.info("[Database] Creating tables...")
    RagBase.metadata.create_all(engine)
    logger.info("[Database] All tables created successfully")
    return engine


def get_session() -> Session:
    """Get a new database session."""
    engine = get_engine()
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


def close_session(session: Session):
    """Close a database session."""
    if session:
        session.close()


# Global session factory
_SessionLocal: Optional[sessionmaker] = None


def init_session_factory():
    """Initialize global session factory."""
    global _SessionLocal
    if _SessionLocal is None:
        engine = get_engine()
        _SessionLocal = sessionmaker(bind=engine)
        logger.info("[Database] Session factory initialized")


def get_db_session() -> Session:
    """Get a session from global factory."""
    init_session_factory()
    return _SessionLocal()


class DatabaseManager:
    """Context manager for database sessions."""

    def __init__(self):
        self.session: Optional[Session] = None

    def __enter__(self) -> Session:
        self.session = get_db_session()
        return self.session

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            if exc_type:
                self.session.rollback()
                logger.error(f"[Database] Transaction rolled back: {exc_val}")
            self.session.close()


# Convenience context manager usage:
# with DatabaseManager() as db:
#     chunks = db.query(RagChunk).filter(...).all()
