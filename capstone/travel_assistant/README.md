# Personal travel assistant (India)

## Scope

* **Who**: One **individual user** per account (email + password and sign-in). The assistant serves **that user only**—no shared family or household model in v1.
* **What**: **Advisory plus links** (ideas, itineraries, tips, and useful URLs). **No bookings** or payments in v1.
* **Language**: **English only** for UI, chat, RAG corpus, and embedding model (v1).

## UI

* Supports **multiple concurrent users** (many accounts); each user sees **only their own** data and sessions.
* **Sign-in**: **email + password** only (no social/OAuth in v1).
* **Settings** to maintain profile and preferences: e.g. name, current location, travel preferences (climate, geography, activities like hiking, etc.).
* **Chat** with the assistant.

## Chatbot — memory model

| Layer | Meaning |
|--------|--------|
| **Session** (current thread) | **Persist** the **full message history** for the thread (replay, audit, rebuilding summaries). **LLM context** uses a **rolling summary** plus the **last N turns** (or a token budget later)—the model does not need the entire transcript once the thread grows. |
| **Long-term memory** | Durable facts and preferences across sessions (e.g. *“we liked Munnar last year”*, *“don’t suggest place X”*). Managed with **[Mem0](https://github.com/mem0ai/mem0)** (OSS): **add / update / search** semantically relevant memories per user; **configure** Mem0 to use **Postgres + pgvector** and **local sentence-transformers** so infra stays consistent with the rest of the stack. **Top‑k** memories merged into the prompt. **Episodic** chat remains in our **messages** tables for UI. **Profile** fields in Settings can stay app-owned or sync patterns—**TBD**. |
| **User profile** | Comes from **Settings** (name, location, stated preferences)—the baseline the assistant should respect alongside long-term memory. |

**Retrieval stack (locked for v1):** episodic **full transcripts** in a **relational DB** for replay; **LLM context** = rolling session summary + last N turns + **top‑k long-term memory** (vector similarity) + RAG chunks—**scoped by `user_id`** for personal data.

## RAG (static knowledge)

* **Embeddings** stored in **Postgres + pgvector** (same DB as app data). Chunks loaded from a **fixed set of markdown** documents.
* **One-time ingestion** pipeline in the codebase (simple v1: no continuous refresh).
* Retrieval is driven by the user’s question, **reasoning**, and **preferences** from profile + memory.

### RAG stack (v1 — decided)

| Layer | Choice | Notes |
|--------|--------|--------|
| **Corpus** | Versioned **markdown** on disk (e.g. `data/guides/`) + optional `rag_documents` row per file (`path`, `checksum`, `corpus_version`) | One-time ingest CLI or startup job. |
| **Chunking** | **`langchain-text-splitters`** — e.g. `MarkdownHeaderTextSplitter` (respect `##` / sections) + token- or char-**recursive** splits under a max chunk size | Thin dependency; travel guides stay structurally sane. **Alternative:** custom split on markdown headers only if you want zero LangChain packages. |
| **Embeddings** | **sentence-transformers** — **one pinned English-only model**, **one output dimension `d`** | **Locked v1:** same model + **`d`** for **RAG chunk ingest**, **RAG query**, and **Mem0** (ingest + search). All `vector(d)` columns and Mem0 embedder config must match. |
| **DB access** | **SQLAlchemy 2.x** + **Alembic** migrations; **psycopg** (v3) driver | Standard FastAPI pairing. |
| **Vectors in Postgres** | **`pgvector` extension** + **`vector(d)`** column on `rag_chunks`; **HNSW** (or **IVFFlat** if you prefer) index on embeddings | `d` = model output dim. Keep **separate** from Mem0 tables. |
| **Python ↔ pgvector types** | **`pgvector` PyPI package** (SQLAlchemy integration) or equivalent | Lets you bind/query vectors cleanly. |
| **Retrieval** | **Cosine / inner-product** similarity in SQL (`<=>` or `<#>` per pgvector docs), **`LIMIT k`**, optional **metadata filter** (e.g. `corpus_version`, `region` in JSON column) | Implemented as a **small service module** returning **Pydantic** `RagChunk` models — **no requirement** for LangChain `PGVector` retriever class. |
| **LangGraph** | **One node** calls `retrieve_rag(query, k, filters)` | Keeps RAG logic testable outside the graph. |
| **Reranking** | **None in v1** | Add cross-encoder or API reranker later if top‑k quality is weak. |
| **Hybrid search** | **Defer** | Optional later: **Postgres `tsvector`** keyword + **RRF** with vector hits for exact place names. |

## Stack & decisions (v1)

* **Client**: **Web** only (no mobile app in v1).
* **Backend**: **FastAPI**.
* **Auth**: **Email + password** only.
* **LLM**: **claude** API.
* **Database**: **PostgreSQL** with **pgvector** for embeddings. **RAG chunks** (guides): our ingestion + tables/indexes. **Long-term memory**: **Mem0** backed by **pgvector** (Mem0’s schema/namespaces—keep separate from RAG tables).
* **Embeddings**: **local** **sentence-transformers**, **English-only**, **one pinned checkpoint** — **same model and same dimension `d`** for **RAG** (chunk + query) and **Mem0** (no separate embedding stack in v1).
* **Memory framework**: **Mem0** for long-term memory lifecycle (extract/add/update/search); wire **claude** (or same LLM) for Mem0’s memory–extraction step if enabled—**TBD** at integration.
* **Mem0 write path (latency)**: **Reply first** — return the assistant message to the client after **Postgres** persistence for the turn; run Mem0 **add/update/extract asynchronously** (e.g. FastAPI `BackgroundTasks`, queue worker, or equivalent) with **retries** on failure. **Mem0 search** (read) stays **on** the request path when the graph routes to it. New facts may be **eventually** visible to search (usually next message)—acceptable for v1.
* **Agent orchestration**: **LangGraph** — **multi-agent** reply path (**three claude agents**: location → weather → reply) plus **conditional retrieval** (Mem0 search, RAG) and **conditional** MCP weather fetch; **router** can take a **short path** (e.g. chitchat → single reply node) without the full chain.
* **Schemas**: **Pydantic v2** for **API** request/response bodies, **LangGraph state** (and router/plan outputs where useful), and **structured LLM outputs** (e.g. routing flags, tool args) so types stay consistent end-to-end.
* **MCP (weather)**: **In-process** with the backend (same process as FastAPI), not a separate MCP host for v1.

## Agents

### Multi-agent reply path (v1 — primary design)

Three **LLM agents** (**claude**), each with a **distinct system role** and **handoff via structured state** (Pydantic in LangGraph):

| Order | Agent | Responsibility | Typical inputs | Output (handoff) |
|-------|--------|----------------|----------------|------------------|
| A | **Location suggester** | Propose **candidate place(s)** from **user message + profile + Mem0 (if retrieved) + RAG chunks (if retrieved)**; stay aligned with guide facts. | Session slice, prefs, top‑k memories, top‑k `RagChunk` | **Structured** shortlist: e.g. `candidates[]`, `rationale[]`, optional `rag_chunk_ids[]` |
| B | **Weather analyst** | For those candidates (and dates/window if known), call **MCP weather**, then summarize **risks** (heat, rain, disruption), **complements** (good windows), **pack/timing** hints—advisory only. | Agent A output + **MCP** payload | **Structured** weather summary tied to places |
| C | **Reply / narrator** | **Single user-facing** message: merges A + B, tone, **links** (from RAG metadata / policy), disclaimers; **does not** invent new places outside A’s list unless explicitly allowed. | A + B + session + profile | Final natural language (+ optional structured links) |

**Retrieval & tools (not separate LLM agents):** **Mem0 search** and **RAG retrieve** run **before** agent A when the **router** enables them. **MCP** is invoked **inside or immediately before** agent B.

**Short path:** Router may skip A→B→C and use **one** lightweight **claude** reply (e.g. greetings, meta questions) without RAG/weather.

### Inventory (full graph)

| # | Role | Always / conditional | Notes |
|---|------|----------------------|--------|
| 1 | **Supervisor** | **Always** | **LangGraph** — state, edges, multi-agent vs short path. |
| 2 | **Router / classifier** | **Always** | Flags: `need_memory_search`, `need_rag`, `need_weather`, `use_multi_agent_path` (or equivalent). |
| 3 | **RAG retriever** | **Conditional** | **Non-LLM** — pgvector top‑k on `rag_chunks`. |
| 4 | **Memory retriever** | **Conditional** | **Non-LLM** — Mem0 search top‑k. |
| 5 | **Location suggester** | **When multi-agent path** | **claude** — agent **A**. |
| 6 | **Weather analyst** | **When multi-agent path** and weather relevant | **claude** + **MCP** — agent **B**; skip B (or MCP) if router says no weather. |
| 7 | **Reply / narrator** | **When multi-agent path** | **claude** — agent **C**. |
| 8 | **Single-turn reply** | **When short path** | **claude** — one call, minimal context. |
| 9 | **Memory writer** | **Async (post-reply)** | Mem0 add/update/extract after HTTP response (retries). |

**Shared infrastructure:** session **summary + last N**; **Postgres** messages; **auth**. **Mem0 internal extraction** (if enabled) remains Mem0’s detail.

### Graph shape (summary)

* **Multi-agent path:** `router` → optional **Mem0 search** → optional **RAG** → **location agent (A)** → **MCP** (if needed) → **weather agent (B)** → **reply agent (C)** → persist assistant message → **async Mem0 write**.  
* **Short path:** `router` → **single claude reply** → persist → async Mem0 (if any).  
* **Conditional skips:** e.g. no RAG if not needed; no **B**/MCP if no places or `need_weather` false.