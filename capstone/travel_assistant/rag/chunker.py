"""Document chunking for RAG.

Splits markdown documents into semantic chunks while preserving structure.
"""

import logging
from typing import Optional
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

logger = logging.getLogger(__name__)

# ===== Chunking Configuration =====
# Markdown header hierarchy for semantic splitting
MARKDOWN_HEADERS_TO_SPLIT_ON = [
    ("#", "Header 1"),
    ("##", "Header 2"),
    ("###", "Header 3"),
]

# Fallback recursive splitting if chunks are still too large
CHUNK_SIZE = 512  # Max tokens per chunk (rough estimate: 4 chars per token)
CHUNK_OVERLAP = 50  # Overlap for context continuity


class DocumentChunker:
    """Chunks markdown documents into semantic pieces."""

    def __init__(
        self,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
    ):
        """
        Initialize chunker.

        Args:
            chunk_size: Target chunk size (characters)
            chunk_overlap: Overlap between chunks for context
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        # Primary splitter: respects markdown structure
        self.markdown_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=MARKDOWN_HEADERS_TO_SPLIT_ON,
            return_each_line=False,
        )

        # Fallback splitter: recursive character splitting
        self.recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", " ", ""],
        )

    def chunk_markdown(self, markdown_text: str) -> list[dict]:
        """
        Chunk a markdown document.

        Args:
            markdown_text: Raw markdown content

        Returns:
            List of chunks with metadata
            Format: [{"content": str, "source_section": str, "metadata": dict}, ...]
        """
        logger.info("[Chunker] Starting markdown document chunking")

        chunks = []

        try:
            # Step 1: Split by markdown headers
            md_chunks = self.markdown_splitter.split_text(markdown_text)
            logger.info(f"[Chunker] Split into {len(md_chunks)} markdown chunks")

            # Step 2: Post-process chunks
            for i, chunk in enumerate(md_chunks):
                # LangChain Document objects have .page_content and .metadata attributes
                content = chunk.page_content if hasattr(chunk, "page_content") else str(chunk)
                metadata = chunk.metadata if hasattr(chunk, "metadata") else {}

                # Extract section information
                source_section = None
                if metadata:
                    # Build section from headers
                    sections = []
                    for level in ["Header 1", "Header 2", "Header 3"]:
                        if level in metadata and metadata[level]:
                            sections.append(metadata[level])
                    source_section = " → ".join(sections) if sections else None

                # If chunk is too large, recursively split
                if len(content) > self.chunk_size:
                    logger.debug(f"[Chunker] Chunk {i} too large ({len(content)} chars), recursively splitting")
                    sub_chunks = self.recursive_splitter.split_text(content)
                    for j, sub_chunk in enumerate(sub_chunks):
                        chunks.append({
                            "content": sub_chunk,
                            "source_section": source_section,
                            "metadata": {**metadata, "chunk_index": j},
                        })
                else:
                    chunks.append({
                        "content": content,
                        "source_section": source_section,
                        "metadata": metadata,
                    })

            logger.info(f"[Chunker] Final: {len(chunks)} chunks after post-processing")

        except Exception as e:
            logger.error(f"[Chunker] Chunking failed: {str(e)}")
            raise

        return chunks


# Global singleton instance
_chunker: Optional[DocumentChunker] = None


def get_chunker() -> DocumentChunker:
    """Get or create global chunker."""
    global _chunker
    if _chunker is None:
        _chunker = DocumentChunker()
    return _chunker


def chunk_markdown(text: str) -> list[dict]:
    """Convenience function: chunk markdown using global chunker."""
    chunker = get_chunker()
    return chunker.chunk_markdown(text)
