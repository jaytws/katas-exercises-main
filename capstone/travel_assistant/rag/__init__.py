"""RAG (Retrieval-Augmented Generation) layer.

Handles document ingestion, chunking, embedding, and semantic retrieval.
"""

from .retriever import retrieve_chunks, retrieve_for_location, hybrid_search
from .ingestion import ingest_corpus, ingest_markdown_file
from .embeddings import embed_text, embed_texts
from .models import RagDocument, RagChunk

__all__ = [
    "retrieve_chunks",
    "retrieve_for_location",
    "hybrid_search",
    "ingest_corpus",
    "ingest_markdown_file",
    "embed_text",
    "embed_texts",
    "RagDocument",
    "RagChunk",
]
