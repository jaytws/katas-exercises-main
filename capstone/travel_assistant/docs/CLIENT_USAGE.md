# Travel Assistant - Client Usage Pattern

## Memory Architecture: Client Responsibility

The graph is **stateless** for conversation. Client maintains messages between turns.

### Three-Layer Memory

1. **Short-term**: Last 5 messages (in state["messages"])
2. **Medium-term**: User profile (in state["user_profile"])
3. **Long-term**: Mem0 searches (populated by node_memory_searcher)

### Simple Usage Example

```python
from travel_assistant.graph.graph import run_graph

class ConversationSession:
    def __init__(self, user_id: str, session_id: str):
        self.user_id = user_id
        self.session_id = session_id
        self.messages = []  # ← Client maintains this
        self.user_profile = {
            "travel_style": "relaxation",
            "budget": "mid-range"
        }

    async def send_message(self, user_message: str):
        """Send message and get reply."""

        # Call graph with current messages
        result = await run_graph(
            user_message=user_message,
            user_id=self.user_id,
            session_id=self.session_id,
            messages=self.messages,  # ← Pass current history
            user_profile=self.user_profile
        )

        # Update local messages with graph's response
        self.messages = result["messages"]  # ← Get updated messages

        return result["reply"]

    async def save_session(self):
        """Save conversation to DB at session end."""
        # Save to database (persistence layer)
        await save_conversation_to_db(
            self.user_id,
            self.session_id,
            self.messages
        )
```

### Flow Per Turn

```
Client                    Graph
───────                   ─────
messages = [...]  ────→  [Hydration]
user_profile = {...}      ├→ Short-term: messages[-5:]
              ────→       ├→ Medium-term: user_profile
                          └→ Long-term: Mem0 search
                             ↓
                        [Router with full context]
                             ↓
                        [Agents]
                             ↓
                        [Save & End]
                          ├→ Append new messages
                          └→ Extract to Mem0
                             ↓
messages = [... + new] ←──── [Returns: reply + updated messages]
                  ↓
              Display to user
```

## Key Points

- ✅ **Zero DB queries per turn** for messages (in-memory)
- ✅ **Client owns messages** (simple responsibility)
- ✅ **Graph is stateless** (scales horizontally)
- ✅ **Mem0 handles long-term** (extraction, search automatic)
- ✅ **Save at end of session** (not per turn)

## Example: Multi-Turn Conversation

```python
session = ConversationSession("user_123", "session_456")

# Turn 1
reply1 = await session.send_message("Where should I go for beaches?")
# session.messages = [
#   {role: "user", content: "Where should I go for beaches?"},
#   {role: "assistant", content: "I suggest Goa, Kerala..."}
# ]

# Turn 2 - messages passed automatically
reply2 = await session.send_message("Tell me more about Goa")
# Mem0 search enriched with:
#   - Last messages (context: user asked about beaches)
#   - User profile (travel_style: relaxation)
#   - Current query (Tell me more about Goa)
# → Better semantic match in Mem0

# Turn 3
reply3 = await session.send_message("Actually, what about Kerala?")
# session.messages now has 6 entries, keeps last 5 for context
```

## Session Lifecycle

```
START
  ↓
session.messages = []

Turn 1-N:
  result = await session.send_message(...)
  session.messages = result["messages"]  # Auto-update

SESSION END:
  await session.save_session()  # Persist to DB
  session.messages = []  # Clear
```

That's it! Simple, clean, efficient.
