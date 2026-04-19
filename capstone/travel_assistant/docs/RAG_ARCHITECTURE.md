# RAG (Retrieval-Augmented Generation) Architecture

## Overview

The RAG layer provides semantic search over travel guides and knowledge base. It consists of four stages:
1. **Ingestion** — Load and chunk markdown documents
2. **Embedding** — Convert chunks to vectors using sentence-transformers
3. **Storage** — Store vectors and metadata in PostgreSQL with pgvector
4. **Retrieval** — Vector similarity search for user queries

---

## Architecture Diagram

```
Travel Guides (Markdown)
    │
    ├─ data/guides/goa.md
    ├─ data/guides/munnar.md
    └─ data/guides/rajasthan.md
    │
    ▼
[Chunker] ────────────────────────┐
  • MarkdownHeaderTextSplitter     │
  • Recursive splitting            │
  (respects ## sections)           │
    │                              │
    ▼                              ▼
[Embeddings]               [Storage]
  • sentence-transformers  • PostgreSQL
  • all-MiniLM-L6-v2      • pgvector ext.
  • 384-dim vectors       • HNSW index
    │                      ▲
    └─────────────────────┤
                           │
                    [RAG Database]
                    ┌──────────────┐
                    │ rag_documents│
                    │ rag_chunks   │
                    │ rag_metadata │
                    └──────────────┘
                           ▲
                           │
                        [Retriever]
                        • Cosine similarity
                        • Top-k retrieval
                        • Metadata filtering
                           ▲
                           │
                    [Graph Nodes]
                    • location_suggester
                    • weather_analyzer
                    • location_detail
```

---

## Components

### 1. **Chunker** (`rag/chunker.py`)

**Purpose**: Split markdown documents into semantic chunks

**Process**:
1. **Markdown Header Splitting**: Respects `#`, `##`, `###` hierarchy
2. **Metadata Preservation**: Tracks section info (e.g., "## Best Time to Visit")
3. **Recursive Fallback**: If chunk > 512 chars, recursively split with 50-char overlap

**Configuration**:
```python
CHUNK_SIZE = 512          # Max characters per chunk
CHUNK_OVERLAP = 50        # Overlap for context
MARKDOWN_HEADERS_TO_SPLIT_ON = [("#", "Header 1"), ("##", "Header 2"), ("###", "Header 3")]
```

**Output Format**:
```python
[
    {
        "content": "chunk text...",
        "source_section": "## Best Time to Visit → October to March",
        "metadata": {"Header 1": "Goa", "Header 2": "Best Time"}
    },
    ...
]
```

---

### 2. **Embeddings** (`rag/embeddings.py`)

**Purpose**: Convert text to dense vectors for similarity search

**Model**:
- **Name**: `all-MiniLM-L6-v2` (Hugging Face)
- **Dimension**: 384
- **Type**: English-only, general-purpose sentence embeddings
- **Device**: CPU (change to CUDA for GPU)

**Design**:
- Global singleton pattern (`get_embedding_manager()`)
- Batch processing for efficiency
- Lazy loading on first use

**Usage**:
```python
from rag.embeddings import embed_text, embed_texts

# Single text
emb = embed_text("Where should I go for a beach vacation?")  # [384] vector

# Batch
embs = embed_texts(["Goa", "Munnar", "Kerala"])  # [[384], [384], [384]]
```

**Important**: Same model used for:
- RAG chunk embeddings
- RAG query embeddings
- Mem0 memory embeddings (future integration)

---

### 3. **Storage** (`rag/models.py`)

**Database Schema**:

#### `rag_documents` table
```sql
id (int, PK)
path (str) — relative path to markdown file
title (str) — human-readable title
checksum (str) — SHA256 for versioning
corpus_version (str) — version tag ("v1")
created_at (datetime)
updated_at (datetime)
```

#### `rag_chunks` table
```sql
id (int, PK)
document_id (int, FK) — reference to rag_documents
content (text) — chunk text
embedding (vector(384)) — pgvector extension
chunk_index (int) — order in document
source_section (str) — "## Header" info
metadata (json) — extra data (region, links, etc.)
corpus_version (str)
created_at (datetime)

INDEX: HNSW on embedding column (fast nearest neighbor)
```

#### `rag_embedding_metadata` table
```sql
id (int, PK)
embedding_model (str) — "all-MiniLM-L6-v2"
embedding_dimension (int) — 384
corpus_version (str) — "v1"
created_at (datetime)
```

**Indexes**:
- HNSW index on `rag_chunks.embedding` — fast vector similarity
- Could add B-tree on `corpus_version` for filtering

---

### 4. **Retriever** (`rag/retriever.py`)

**Purpose**: Find relevant chunks for user queries

**Algorithm**:
```
1. Embed user query using same model
2. Compute cosine similarity with all chunks
3. Return top-k chunks above threshold
4. (Optional) apply metadata filters
```

**Function**: `retrieve_chunks(query, session, k=5, threshold=0.3, corpus_version="v1")`

**SQL Generated**:
```sql
SELECT * FROM rag_chunks
WHERE corpus_version = 'v1'
ORDER BY embedding <=> query_embedding  -- pgvector cosine distance
LIMIT 5
```

**Output Format**:
```python
[
    {
        "chunk_id": 42,
        "content": "chunk text...",
        "source_section": "## Best Time to Visit",
        "similarity": 0.87,
        "metadata": {...},
        "document_id": 1,
        "corpus_version": "v1"
    },
    ...
]
```

**Variants**:
- `retrieve_for_location(location_name, session, k)` — Location-specific guide
- `hybrid_search(query, session, k, use_keyword)` — Semantic + keyword (future)

---

### 5. **Ingestion** (`rag/ingestion.py`)

**Purpose**: One-time pipeline to load documents into RAG

**Process**:
```
For each markdown file:
  1. Compute SHA256 checksum
  2. Create RagDocument record
  3. Chunk markdown
  4. Embed chunks
  5. Create RagChunk records
  6. Commit to DB
```

**Functions**:

#### `ingest_markdown_file(file_path, session, corpus_version)`
Ingest a single file. Skips if already ingested (same checksum).

#### `ingest_corpus(data_path, session, corpus_version, skip_if_exists)`
Ingest all `.md` files in a directory.
- Records embedding metadata once per corpus version
- Logs progress
- Continues on individual file errors

**Usage**:
```python
from rag.ingestion import ingest_corpus
from db import get_session

session = get_session()
documents = ingest_corpus(
    data_path=Path("rag/data/guides"),
    session=session,
    corpus_version="v1",
    skip_if_exists=True
)
```

---

## Database Setup

### PostgreSQL (Production)

```bash
# Install PostgreSQL
brew install postgresql

# Create database
createdb travel_assistant

# Enable pgvector extension
psql travel_assistant -c "CREATE EXTENSION IF NOT EXISTS vector;"

# Set connection
export DATABASE_URL="postgresql://user:password@localhost:5432/travel_assistant"
```

### SQLite (Local Development)

```python
# Default: travel_assistant.db (local file)
DATABASE_URL = "sqlite:///travel_assistant.db"

# No setup needed; SQLAlchemy creates automatically
```

### Initialize Database

```python
from db import init_db

init_db()  # Creates all tables
```

---

## Integration with Graph

### Graph Nodes that Use RAG

#### 1. **location_suggester node**
```python
rag_chunks = session.query(RagChunk).search(user_message)  # (simulated)
# or
rag_chunks = retrieve_chunks(user_message, session, k=5)

candidates = await suggest_locations(
    user_message=state["user_message"],
    rag_chunks=rag_chunks,  # ← RAG results feed location suggester
    ...
)
```

#### 2. **location_detail node**
```python
rag_chunks = retrieve_for_location(
    location_name=state["referenced_location"],
    session=session,
    k=5
)

detail = await provide_location_details(
    location_name=location_name,
    rag_chunks=rag_chunks,  # ← Detailed guides for location
    ...
)
```

#### 3. **reply_narrator node**
```python
# RAG metadata used for curating links
rag_metadata = [c.get("metadata") for c in state["rag_chunks"]]

reply = await narrate_reply(
    location_candidates=state["location_candidates"],
    rag_metadata=rag_metadata,  # ← For linking to resources
    ...
)
```

---

## Sample Workflow

### Turn 1: "Where should I go for a beach vacation in October?"

```
User Input
  ↓
[Graph Router] → multi-agent path
  ↓
[RAG Retriever Node] (if need_rag=true)
  Query: "beach vacation october"
  ↓
  retrieve_chunks()
  ↓
  Returns: chunks about Goa (Oct best), Varkala, Palolem
  ↓
[Location Suggester Agent]
  Input: User query + RAG chunks
  Output: [Goa (rank 1), Palolem (rank 2), ...]
  ↓
[Weather Analyzer]
  Input: Locations + RAG weather data
  Output: Risks, advantages, packing tips
  ↓
[Critic]
  Validates: "Goa in Oct = perfect (not monsoon)"
  ✓ All suitable
  ↓
[Reply Narrator]
  Synthesizes response with RAG-based links
  Output: User-facing recommendation
```

### Turn 2: "Tell me more about Goa"

```
User Input
  ↓
[Graph Router] → detail path (is_detail_request=true, referenced_location="Goa")
  ↓
[RAG Retriever] for Goa specifically
  retrieve_for_location("Goa", session, k=5)
  ↓
  Returns: Goa overview, beaches, food, activities, costs
  ↓
[Location Detail Agent]
  Input: RAG chunks about Goa
  Output: Comprehensive guide (highlights, budget, tips)
  ↓
[Reply Narrator]
  Wraps detail response
  Output: Detailed guide message
```

---

## Configuration & Tuning

### Chunk Size
- **Too small** (< 256 chars): Loses context, fragmented
- **Too large** (> 1024 chars): Too much unrelated info
- **Optimal**: 512 chars (default)

### Embedding Model
- **all-MiniLM-L6-v2**: Fast, general-purpose, 384-dim
- **Alternatives**: all-MiniLM-L12-v2 (slower, more accurate)
- **Note**: Changing model requires re-embedding entire corpus

### Retrieval Parameters
- **k**: Top-k results (default: 5)
- **threshold**: Min similarity (default: 0.3)
- **metadata_filter**: Optional filtering (future use)

### Vector Index
- **HNSW**: Fast approximate nearest neighbor (default)
- **IVFFlat**: Alternative; good for very large corpora

---

## File Structure

```
rag/
├── __init__.py              # Package exports
├── models.py                # SQLAlchemy models
├── embeddings.py            # Sentence-transformers wrapper
├── chunker.py               # Markdown chunking
├── retriever.py             # Vector similarity search
├── ingestion.py             # One-time ingestion pipeline
├── data/
│   └── guides/
│       ├── goa.md           # Sample travel guide
│       ├── munnar.md        # (to add)
│       └── rajasthan.md     # (to add)
└── (vector embeddings are stored in DB, not files)

db.py                        # SQLAlchemy connection & sessions
```

---

## Next Steps

1. **Add More Guides**: Create `.md` files for Munnar, Rajasthan, etc.
2. **Run Ingestion**: Load guides into database
3. **Test Retrieval**: Query RAG and verify relevance
4. **Integrate with Graph**: Wire RAG retriever into graph nodes
5. **Optimize Performance**: Add caching, pre-compute embeddings
6. **Hybrid Search** (Future): Add Postgres `tsvector` for keyword matching

---

## Troubleshooting

| Issue | Cause | Solution |
|-------|-------|----------|
| Irrelevant chunks returned | Query ambiguous | Add context/clarification |
| Missing chunks | Low similarity threshold | Lower threshold or add query expansion |
| Slow retrieval | Large corpus, no index | Ensure HNSW index on embedding column |
| pgvector not found | Extension not enabled | Run: `CREATE EXTENSION vector` |
| Embedding dimension mismatch | Wrong model | Use `all-MiniLM-L6-v2` (384-dim) |
