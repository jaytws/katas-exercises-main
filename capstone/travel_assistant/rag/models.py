"""SQLAlchemy models for RAG storage.

Defines database schema for RAG chunks and documents.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Float, JSON, Index
from sqlalchemy.ext.declarative import declarative_base
from pgvector.sqlalchemy import Vector

Base = declarative_base()


class RagDocument(Base):
    """Source document metadata for RAG."""

    __tablename__ = "rag_documents"

    id = Column(Integer, primary_key=True)
    path = Column(String(255), unique=True, nullable=False)  # e.g., "data/guides/goa.md"
    title = Column(String(255), nullable=False)  # e.g., "Goa Travel Guide"
    checksum = Column(String(64), nullable=False)  # SHA256 for versioning
    corpus_version = Column(String(50), default="v1")  # Version identifier
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<RagDocument(path={self.path}, corpus_version={self.corpus_version})>"


class RagChunk(Base):
    """Vector embeddings for RAG document chunks."""

    __tablename__ = "rag_chunks"

    id = Column(Integer, primary_key=True)
    document_id = Column(Integer, nullable=False)  # Foreign key to RagDocument
    content = Column(Text, nullable=False)  # Chunk text
    embedding = Column(Vector(384), nullable=False)  # Vector (dimension = 384 for all-MiniLM-L6-v2)
    chunk_index = Column(Integer, nullable=False)  # Order in document
    source_section = Column(String(255), nullable=True)  # e.g., "## Best Time to Visit"
    chunk_metadata = Column(JSON, name="metadata", default={})  # Extra metadata: region, category, links, etc.
    corpus_version = Column(String(50), default="v1")  # Track which corpus version
    created_at = Column(DateTime, default=datetime.utcnow)

    # Index for fast vector similarity search
    __table_args__ = (
        Index("ix_rag_chunks_embedding", "embedding", postgresql_using="hnsw"),
    )

    def __repr__(self):
        return f"<RagChunk(doc_id={self.document_id}, chunk={self.chunk_index})>"


class RagEmbeddingMetadata(Base):
    """Track embedding configuration used."""

    __tablename__ = "rag_embedding_metadata"

    id = Column(Integer, primary_key=True)
    embedding_model = Column(String(255), nullable=False)  # e.g., "all-MiniLM-L6-v2"
    embedding_dimension = Column(Integer, nullable=False)  # e.g., 384
    corpus_version = Column(String(50), unique=True, nullable=False)  # One per version
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<RagEmbeddingMetadata(model={self.embedding_model}, dim={self.embedding_dimension})>"


class ConversationHistory(Base):
    """Stores conversation history for UI and session management."""

    __tablename__ = "conversation_history"

    id = Column(Integer, primary_key=True)
    session_id = Column(String(255), nullable=False, index=True)  # Session identifier
    user_id = Column(String(255), nullable=False, index=True)  # User identifier
    user_message = Column(Text, nullable=False)  # User's input
    assistant_reply = Column(Text, nullable=False)  # Assistant's response
    reply_metadata = Column(JSON, name="metadata", default={})  # Extra metadata: routing decision, agents used, etc.
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Composite index for fast session/user lookups
    __table_args__ = (
        Index("ix_conversation_session_user", "session_id", "user_id"),
        Index("ix_conversation_session_time", "session_id", "created_at"),
    )

    def __repr__(self):
        return f"<ConversationHistory(session={self.session_id}, user={self.user_id}, turn={self.id})>"


class User(Base):
    """Application user accounts with travel preferences."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)  # SHA-256 hex digest
    preferences = Column(JSON, default={})  # Travel preferences: travel_style, budget, preferred_regions, interests
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<User(username={self.username}, email={self.email})>"
