"""Embedding model management for RAG.

Handles sentence-transformers model loading and inference.
All components use the same model for consistency.
"""

import logging
from typing import Optional
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

# ===== Global Embedding Configuration =====
# Locked for v1: same model, same dimension across RAG and Mem0
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384
EMBEDDING_BATCH_SIZE = 32


class EmbeddingManager:
    """Manages sentence-transformers model for embeddings."""

    def __init__(
        self,
        model_name: str = EMBEDDING_MODEL_NAME,
        cache_folder: Optional[str] = None,
    ):
        """
        Initialize embedding manager.

        Args:
            model_name: Sentence-transformers model name
            cache_folder: Optional folder to cache model weights locally
        """
        self.model_name = model_name
        self.cache_folder = cache_folder
        self.model: Optional[SentenceTransformer] = None

    def load(self) -> None:
        """Load the embedding model."""
        if self.model is not None:
            logger.info(f"[Embeddings] Model {self.model_name} already loaded")
            return

        logger.info(f"[Embeddings] Loading model: {self.model_name}")
        try:
            self.model = SentenceTransformer(
                self.model_name,
                cache_folder=self.cache_folder,
                device="cpu",  # Use CPU by default; change to "cuda" for GPU
            )
            logger.info(
                f"[Embeddings] Model loaded successfully. Dimension: {self.model.get_sentence_embedding_dimension()}"
            )
        except Exception as e:
            logger.error(f"[Embeddings] Failed to load model: {str(e)}")
            raise

    def embed_text(self, text: str) -> list[float]:
        """
        Embed a single text string.

        Args:
            text: Text to embed

        Returns:
            List of floats (embedding vector)
        """
        if self.model is None:
            self.load()

        return self.model.encode(text, convert_to_numpy=False).tolist()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        Embed multiple texts (batch).

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        if self.model is None:
            self.load()

        embeddings = self.model.encode(
            texts,
            batch_size=EMBEDDING_BATCH_SIZE,
            convert_to_numpy=False,
            show_progress_bar=False,
        )
        return [emb.tolist() for emb in embeddings]

    def get_dimension(self) -> int:
        """Get embedding dimension."""
        if self.model is None:
            self.load()
        return self.model.get_sentence_embedding_dimension()


# Global singleton instance
_embedding_manager: Optional[EmbeddingManager] = None


def get_embedding_manager() -> EmbeddingManager:
    """Get or create global embedding manager."""
    global _embedding_manager
    if _embedding_manager is None:
        _embedding_manager = EmbeddingManager()
        _embedding_manager.load()
    return _embedding_manager


def embed_text(text: str) -> list[float]:
    """Convenience function: embed single text using global manager."""
    manager = get_embedding_manager()
    return manager.embed_text(text)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Convenience function: embed multiple texts using global manager."""
    manager = get_embedding_manager()
    return manager.embed_texts(texts)
