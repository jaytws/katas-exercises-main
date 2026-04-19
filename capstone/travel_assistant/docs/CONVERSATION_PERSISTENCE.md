# Conversation Persistence & History Management

Complete message persistence system for UI conversation loading and session management.

## Architecture

```
┌─────────────────────────────────────────┐
│  Graph Execution (node_save_and_end)    │
│  - User message + Assistant reply       │
│  - Session ID, User ID, Metadata        │
└────────────┬────────────────────────────┘
             │
             ↓
┌─────────────────────────────────────────┐
│  ConversationHistory Table (SQLAlchemy) │
│  - id, session_id, user_id              │
│  - user_message, assistant_reply        │
│  - created_at, metadata                 │
└────────────┬────────────────────────────┘
             │
             ↑─────────────────────┐
             │                     │
    ┌────────▼───────────┐  ┌──────▼──────────────┐
    │  UI Conversation   │  │  node_hydrate       │
    │  History Loader    │  │  Auto-loads context │
    │                    │  │  if no messages     │
    └────────────────────┘  └─────────────────────┘
```

## Implementation Components

### 1. Database Model (rag/models.py)

```python
class ConversationHistory(Base):
    """Stores conversation history for UI and session management."""

    __tablename__ = "conversation_history"

    id = Column(Integer, primary_key=True)
    session_id = Column(String(255), nullable=False, index=True)
    user_id = Column(String(255), nullable=False, index=True)
    user_message = Column(Text, nullable=False)
    assistant_reply = Column(Text, nullable=False)
    reply_metadata = Column(JSON, default={})  # Routing, agents used, etc.
    created_at = Column(DateTime, default=datetime.utcnow)
```

**Indices:**
- `session_id` - Fast session lookups
- `user_id` - Fast user lookups
- `created_at` - Time-based queries
- Composite: `(session_id, user_id)`
- Composite: `(session_id, created_at)`

### 2. Graph Node (graph/graph.py)

**node_save_and_end:**
```python
def node_save_and_end(state: AgentState):
    """Save messages, extract Mem0 learnings, persist to DB, end execution."""

    # Step 1: Update state messages
    state["messages"].append({"role": "assistant", "content": reply})

    # Step 2: Extract Mem0 learnings (non-blocking)
    extract_and_save_conversation(...)

    # Step 3: Persist to ConversationHistory table (non-blocking)
    db.add(ConversationHistory(
        session_id=state["session_id"],
        user_id=state["user_id"],
        user_message=state["user_message"],
        assistant_reply=reply_str,
        reply_metadata={
            "routing_decision": state.get("routing_decision"),
            "agents_used": state.get("agents_used", []),
            "rag_used": state.get("rag_used", False),
        }
    ))
    db.commit()
```

### 3. Hydration Node Enhancement (graph/nodes.py)

**node_hydrate now:**
- Accepts messages from client (explicit stateless)
- **OR** loads from database if messages are empty
- Automatically fetches last 3 turns from ConversationHistory
- Maintains backward compatibility

```python
async def node_hydrate(state: AgentState):
    messages = state.get("messages", [])

    # Auto-load if not provided
    if not messages and state.get("session_id"):
        messages = get_recent_messages_for_graph(
            session_id=state["session_id"],
            user_id=state["user_id"],
            num_turns=3,
        )
        state["messages"] = messages
```

### 4. Utility Functions (conversation.py)

#### Get Conversation History
```python
get_conversation_history(session_id, user_id=None, limit=100) -> List[dict]
```
Returns all messages for a session, formatted for UI display.

**Returns:**
```python
[
    {
        "id": 1,
        "session_id": "test_session_001",
        "user_id": "test_user_001",
        "user_message": "Where should I go?",
        "assistant_reply": "I recommend Goa...",
        "created_at": "2026-04-19T10:30:00",
        "metadata": {
            "routing_decision": "multi-agent",
            "agents_used": ["suggester", "weather", "narrator"],
            "rag_used": True,
        }
    },
    ...
]
```

#### Load Messages for Graph
```python
get_recent_messages_for_graph(session_id, user_id, num_turns=3) -> List[dict]
```
Formats recent messages for LangGraph state (used by node_hydrate).

**Returns:**
```python
[
    {"role": "user", "content": "Where should I go?"},
    {"role": "assistant", "content": "I recommend..."},
    {"role": "user", "content": "Tell me more about Goa"},
    {"role": "assistant", "content": "Goa is..."},
]
```

#### Clear Conversation History
```python
clear_conversation_history(session_id, user_id=None) -> bool
```
Delete messages for testing/cleanup.

## Usage Examples

### Example 1: Client Passes Messages Explicitly (Original Pattern)

```python
# Turn 1
result1 = await run_graph(
    user_message="Where should I go?",
    session_id="session_001",
    user_id="user_001",
    messages=[],  # Empty - start new session
)
# Automatically saved to DB

# Turn 2 - Client loads and passes history
messages_so_far = result1.get("messages", [])
result2 = await run_graph(
    user_message="Tell me more about Goa",
    session_id="session_001",
    user_id="user_001",
    messages=messages_so_far,  # Explicit history
)
# Automatically saved to DB
```

### Example 2: Graph Auto-Loads from DB (New Pattern)

```python
# Turn 1
result1 = await run_graph(
    user_message="Where should I go?",
    session_id="session_001",
    user_id="user_001",
    messages=[],  # Empty
)
# node_hydrate loads from DB (empty), stores result in DB

# Turn 2 - Client doesn't need to track messages
result2 = await run_graph(
    user_message="Tell me more about Goa",
    session_id="session_001",
    user_id="user_001",
    messages=[],  # Empty - graph will auto-load last 3 turns!
)
# node_hydrate auto-loads from DB, stores result in DB
```

### Example 3: Load History for UI

```python
from travel_assistant.conversation import get_conversation_history

# Get full conversation for UI
conversation = get_conversation_history(
    session_id="session_001",
    user_id="user_001",
    limit=100,
)

# Render in UI:
for turn in conversation:
    print(f"User: {turn['user_message']}")
    print(f"Assistant: {turn['assistant_reply']}")
    print(f"Time: {turn['created_at']}")
    print(f"Metadata: {turn['metadata']}")
```

## Database Table Creation

The `ConversationHistory` table is automatically created when `init_db()` is called:

```python
from travel_assistant.db import init_db

# This creates:
# - rag_documents
# - rag_chunks
# - rag_embedding_metadata
# - conversation_history (NEW)
init_db()
```

## Error Handling

All database operations are **non-blocking**:
- If database save fails in `node_save_and_end`, graph continues (logs warning)
- If database load fails in `node_hydrate`, graph continues with empty context (logs warning)
- UI loading failures are graceful (returns empty list, not exception)

This ensures the graph never breaks due to database issues.

## Performance Considerations

### Indices Ensure Fast Queries

```sql
-- Session lookups (most common)
SELECT * FROM conversation_history WHERE session_id = ?
-- Uses: ix_session_user or ix_session_time

-- User lookups
SELECT * FROM conversation_history WHERE user_id = ?
-- Uses: user_id index

-- Recent messages for graph
SELECT * FROM conversation_history
WHERE session_id = ? AND user_id = ?
ORDER BY created_at DESC LIMIT 3
-- Uses: ix_session_time (composite)
```

### Metadata Field

Store routing decisions, agents used, and other metadata for analytics:

```python
reply_metadata = {
    "routing_decision": "multi-agent",
    "agents_used": ["suggester", "weather", "critic", "narrator"],
    "rag_used": True,
    "memory_retrieved": 2,
}
```

## Migration & Data Retention

### First Run
```bash
python -m capstone.travel_assistant.main
# init_db() creates conversation_history table
```

### Data Retention Policy (Optional)
```python
# Add to conversation.py for archival
def archive_old_conversations(days=90):
    """Archive conversations older than N days."""
    cutoff = datetime.utcnow() - timedelta(days=days)
    with DatabaseManager() as db:
        old_records = db.query(ConversationHistory).filter(
            ConversationHistory.created_at < cutoff
        ).all()
        # Archive to separate table or file
```

## Future Enhancements

1. **Search** - Full-text search across messages
2. **Analytics** - Track agent usage, routing patterns
3. **Feedback** - Store user feedback/ratings on responses
4. **Export** - Export conversations to JSON/PDF
5. **Archival** - Automatic cleanup of old conversations
6. **Sharing** - Share conversation history with other users
