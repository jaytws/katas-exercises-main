# Graph Integration with RAG Layer

## Updated Graph Architecture

The graph now includes **retrieval nodes** that fetch RAG chunks and memories before agents execute.

```
START
  ↓
[Router]
  ├─ use_short_path=true
  │  └─ [General Reply] → Save → END
  │
  └─ multi-agent/detail paths
     ├─ [RAG Retriever] ← NEW
     │  │  • Fetches chunks based on user query or location
     │  │  • Conditional: only if router_flags.need_rag=true
     │  │
     │  └─ [Memory Searcher] ← NEW
     │     │  • Searches user's long-term memory
     │     │  • Conditional: only if router_flags.need_memory_search=true
     │     │  • v1: placeholder (Mem0 integration coming)
     │     │
     │     └─ [Next Phase] ← Routing logic
     │        ├─ is_detail_request=true → [Location Detail]
     │        │  └─ [Reply Narrator] → Save → END
     │        │
     │        └─ is_detail_request=false → [Location Suggester] (multi-agent)
     │           └─ [Weather Analyzer]
     │              └─ [Critic]
     │                 └─ [Reply Narrator] → Save → END

Error handling: Any failure → error_handler → Save → END
```

---

## New Nodes

### 1. **RAG Retriever** (`graph/retrieval.py`)

**Purpose**: Fetch semantically relevant document chunks

**Trigger**: `router_flags.need_rag == True`

**Process**:
```python
if is_detail_request and referenced_location:
    chunks = retrieve_for_location(location_name)
else:
    chunks = retrieve_chunks(user_message)
```

**Output**:
- `state["rag_chunks"]` ← list of chunks with content, similarity, metadata

**Example**:
```python
User: "Where should I go for a beach vacation in October?"
  ↓
router_flags.need_rag = true
  ↓
retrieve_chunks("Where should I go for a beach vacation in October?", k=5)
  ↓
Returns: [
  {
    "chunk_id": 42,
    "content": "Goa is a perfect beach destination with clear skies in October...",
    "source_section": "## Best Time to Visit",
    "similarity": 0.87,
    "metadata": {"region": "Goa", ...}
  },
  ...
]
```

---

### 2. **Memory Searcher** (`graph/retrieval.py`)

**Purpose**: Retrieve user's long-term memory facts

**Trigger**: `router_flags.need_memory_search == True`

**Process**:
```python
# v1: Placeholder
# Will integrate Mem0 in next phase
memories = []  # Empty for now
```

**Output**:
- `state["memories"]` ← list of memory facts

**Future (v2)**:
```python
memories = mem0_client.search(
    query=user_message,
    user_id=user_id,
    limit=3
)
```

**Example**:
```python
User: "I'd like to go back to Goa again"
  ↓
router_flags.need_memory_search = true
  ↓
memories = mem0.search("Goa", user_id)
  ↓
Returns: [
  {"memory": "User visited Goa in January and loved the beaches"},
  {"memory": "User prefers calm beaches over crowded ones"},
  ...
]
```

---

### 3. **Next Phase Router** (Intermediate node)

**Purpose**: Route after retrieval to either detail path or multi-agent path

**Logic**:
```python
if state["is_detail_request"]:
    return "location_detail"
else:
    return "location_suggester"
```

**Bridges**:
- Retrieval nodes (rag_retriever, memory_searcher)
- Agent pipeline (location_suggester OR location_detail)

---

## Agent Integration

### Location Suggester Agent

Now receives **RAG chunks** to ground suggestions in knowledge base:

```python
candidates = await suggest_locations(
    user_message="Where to go for beach vacation?",
    user_profile=state["user_profile"],
    rag_chunks=state["rag_chunks"],  # ← FROM RAG RETRIEVER
    memories=state["memories"],      # ← FROM MEMORY SEARCHER
)
```

**Agent prompt**: "Use provided travel guides to suggest specific locations"

---

### Location Detail Agent

Receives **location-specific RAG chunks**:

```python
detail = await provide_location_details(
    location_name="Goa",
    rag_chunks=state["rag_chunks"],  # ← Goa-specific guides
    weather_data=None,
    user_profile=state["user_profile"],
    user_message=state["user_message"],
)
```

---

### Weather Analyzer

Optionally uses RAG weather metadata:

```python
weather_analysis = await analyze_weather(
    location_candidates=state["location_candidates"],
    weather_data=None,  # TODO: extract from RAG metadata
    user_message=state["user_message"],
    travel_dates=state.get("user_profile", {}).get("travel_dates"),
)
```

---

### Reply Narrator

Uses RAG metadata for curating links:

```python
reply = await narrate_reply(
    location_candidates=state["location_candidates"],
    weather_analysis=state["weather_analysis"],
    user_message=state["user_message"],
    user_profile=state["user_profile"],
    rag_metadata=state["rag_chunks"],  # ← For suggested links
)
```

---

## State Flow

### Multi-Agent Recommendation Path

```
Turn 1: "Where should I go for beach vacation in October?"

Initial State:
  user_message: "Where should I go..."
  user_profile: {travel_style: "beach_relaxation"}
  messages: [...]

Router Node:
  router_flags = {
    use_short_path: false,
    is_detail_request: false,
    need_rag: true,
    need_memory_search: false,
    ...
  }

RAG Retriever Node:
  router_flags.need_rag = true → retrieve_chunks()
  state["rag_chunks"] = [
    {chunk_id: 42, content: "Goa beach...", similarity: 0.87, ...},
    {chunk_id: 43, content: "Palolem beach...", similarity: 0.84, ...},
    ...
  ]

Memory Searcher Node:
  router_flags.need_memory_search = false → skip
  state["memories"] = []

Next Phase Router:
  is_detail_request = false → "location_suggester"

Location Suggester Node:
  Input: user_message + rag_chunks + memories
  Output: {
    candidates: [
      {rank: 1, place_name: "Goa", ...},
      {rank: 2, place_name: "Palolem", ...},
      ...
    ]
  }

Weather Analyzer Node:
  Input: candidates + rag data
  Output: risks, advantages, packing tips

Critic Node:
  Input: candidates + weather
  Output: validated/re-ranked candidates

Reply Narrator Node:
  Input: candidates + weather + rag_metadata
  Output: Natural language response with links

Save & End:
  state["messages"].append(assistant_reply)
  state["previous_candidates"] = ["Goa", "Palolem", ...]
```

### Detail Request Path

```
Turn 2: "Tell me more about Goa"

Initial State:
  user_message: "Tell me more about Goa"
  previous_candidates: ["Goa", "Palolem", ...]
  ...

Router Node:
  router_flags = {
    use_short_path: false,
    is_detail_request: true,
    referenced_location: "Goa",
    need_rag: true,
    need_memory_search: false,
    ...
  }

RAG Retriever Node:
  is_detail_request = true
  retrieve_for_location("Goa")
  state["rag_chunks"] = [
    {chunk_id: 42, content: "Goa overview...", ...},
    {chunk_id: 45, content: "Goa beaches...", ...},
    {chunk_id: 46, content: "Goa food...", ...},
    ...
  ]

Memory Searcher Node:
  Skip (need_memory_search=false)

Next Phase Router:
  is_detail_request = true → "location_detail"

Location Detail Node:
  Input: location_name="Goa" + rag_chunks
  Output: comprehensive guide

Reply Narrator Node:
  Wraps detail in conversational response

Save & End
```

---

## Configuration

### Retrieval Parameters

In `graph/retrieval.py`:
```python
DEFAULT_RAG_K = 5           # Top 5 chunks
DEFAULT_MEMORY_K = 3        # Top 3 memories
SIMILARITY_THRESHOLD = 0.3  # (in retriever.py)
```

### Conditional Execution

Retrieval nodes execute **only if router flags require them**:

```python
# RAG retriever only if need_rag=true
if not router_flags.need_rag:
    state["rag_chunks"] = []
    return state  # Skip retrieval
```

This avoids unnecessary API/DB calls for chitchat or when RAG not needed.

---

## Error Handling

Each retrieval node has:
- **Iteration tracking** — Aborts at max_iterations=10
- **Retry logic** — Max 3 retries per node
- **Error routing** — Failures → error_handler → save_and_end

```python
try:
    chunks = retrieve_chunks(...)
    state["rag_chunks"] = chunks
    state["error"] = None
except Exception as e:
    state["retry_count"] += 1
    if state["retry_count"] >= 3:
        state["error"] = f"RAG failed: {e}"
        return state  # Error handler will catch
```

---

## Integration Points

| Agent | Uses RAG? | Uses Memory? | RAG Purpose |
|-------|-----------|--------------|-------------|
| Location Suggester | ✅ | ✅ | Ground suggestions in guides |
| Weather Analyzer | ⚠️ (optional) | ❌ | Extract weather info |
| Location Detail | ✅ | ❌ | Detailed guide for location |
| Reply Narrator | ✅ (metadata) | ❌ | Curate links & resources |
| Critic | ⚠️ (optional) | ❌ | Validate against guides |

---

## Next Steps

1. **Test RAG Integration**
   - Run graph with sample query
   - Verify chunks appear in agent context
   - Check quality of location suggestions

2. **Memory Integration** (Phase 2)
   - Integrate Mem0
   - Replace placeholder in memory_searcher

3. **Performance Optimization**
   - Add caching for frequent queries
   - Profile retrieval latency
   - Consider async retrieval

4. **RAG Expansion**
   - Add more travel guides (Munnar, Rajasthan, etc.)
   - Improve chunking for better context
   - Add hybrid search (keyword + semantic)

---

## Testing the Flow

```python
from graph import run_graph

# Turn 1: Recommendation
result = await run_graph(
    user_message="Where should I go for beach vacation in October?",
    user_id="test_user",
    session_id="test_session",
    user_profile={"travel_style": "relaxation", "budget": "mid-range"}
)

print(result["reply"])  # Should reference Goa, Palolem, etc.
print(result["previous_candidates"])  # ["Goa", "Palolem", ...]

# Turn 2: Detail request
result2 = await run_graph(
    user_message="Tell me more about Goa",
    user_id="test_user",
    session_id="test_session",
    messages=result["messages"],  # Pass conversation history
)

print(result2["reply"])  # Detailed Goa guide
```
