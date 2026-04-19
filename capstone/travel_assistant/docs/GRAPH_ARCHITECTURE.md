# Travel Assistant Graph Architecture

## Overview

The graph orchestrates 7 Pydantic AI agents through LangGraph, routing requests intelligently and handling errors gracefully. It supports three execution paths: **short-path** (chitchat), **detail-request** (follow-ups), and **multi-agent** (recommendations).

---

## Graph Paths

### Path 1: Short Path (Chitchat)
```
START → Router (use_short_path=true)
  ↓
General Reply (lightweight response)
  ↓
Save & End → END
```

**When:** User asks chitchat, meta questions, or non-travel queries
**Example:** "Hi!", "How do you work?", "Can I book flights?"
**Latency:** 1 agent call (~1-2s)

---

### Path 2: Detail Request (Follow-ups)
```
START → Router (is_detail_request=true)
  ↓
Location Detail (in-depth guide)
  ↓
Reply Narrator (synthesize response)
  ↓
Save & End → END
```

**When:** User asks for details about a previously suggested location
**Example:** "Tell me more about Goa", "What's the budget for Munnar?"
**Latency:** 2 agent calls (~3-4s)
**Requires:** Router detects referenced location matches previous candidates

---

### Path 3: Multi-Agent (Recommendation)
```
START → Router (use_short_path=false, is_detail_request=false)
  ↓
Location Suggester (ranks 1-5)
  ↓
Weather Analyzer (analyzes risks/advantages)
  ↓
Critic (validates & re-ranks)
  ↓
Reply Narrator (synthesizes response)
  ↓
Save & End → END
```

**When:** User asks for travel recommendations
**Example:** "Where should I go for a beach vacation?", "Best hill station for summer?"
**Latency:** 4 agent calls (~6-8s)
**Quality:** Highest; multi-agent validation ensures better recommendations

---

## Error Handling & Retry Logic

### Iteration Tracking
- **Iteration Counter:** Increments with every node execution
- **Max Iterations:** 10 (hard limit to prevent infinite loops)
- **Failure Mode:** If `iteration_count > max_iterations`, abort and route to error handler

### Retry Logic
- **Per-Node Retry Count:** Tracks failures for individual nodes
- **Max Retries:** 3 attempts per node (configurable)
- **Failure Mode:** If `retry_count >= max_retries`, route to error handler

### Error Handler
```
Any Node (failure)
  ↓
Error Handler (logs error, formats response)
  ↓
Save & End → END
```

**Behavior:**
- Logs last node that failed
- Returns user-friendly error message
- Preserves conversation state for next attempt

### Why No Infinite Loops

1. **Iteration Counter** — Each node increments; aborts at 10
2. **No Backward Loops** — Graph only moves forward (no recursion)
3. **Conditional Edges** — Deterministic routing based on state flags
4. **Retry Exhaustion** — Node fails permanently after 3 retries

---

## State Flow

```python
AgentState {
    # User & Session
    user_id, session_id, user_message, user_profile, messages

    # Routing
    router_flags, is_detail_request, referenced_location

    # Retrieval (optional)
    rag_chunks, memories

    # Multi-Agent Outputs
    location_candidates, weather_analysis, critic_output

    # Detail Path Output
    location_details

    # Final Reply
    reply

    # Control
    error, iteration_count, max_iterations, retry_count, max_retries
}
```

---

## Agent Call Sequence

### Multi-Agent Path (Full)
1. **Router** — Classifies intent, sets flags
2. **Location Suggester** — Generates 1-5 candidates with ranking
3. **Weather Analyzer** — Analyzes risks, advantages, MCP weather tool
4. **Critic** — Validates consistency, re-ranks if needed
5. **Reply Narrator** — Synthesizes final user-facing response

### Detail Path
1. **Router** — Detects detail request, extracts location name
2. **Location Detail** — Provides in-depth guide (highlights, budget, tips)
3. **Reply Narrator** — Wraps detail response

### Short Path
1. **Router** — Detects short path
2. **General Reply** — Lightweight response (no agents needed)

---

## Conditional Routing Logic

**Router Edge** → Decides initial path:
```python
if error:
    → error_handler
elif use_short_path:
    → general_reply
elif is_detail_request:
    → location_detail
else:
    → location_suggester (multi-agent path)
```

**Other Edges** → Check for errors/retries:
```python
if error:
    → error_handler
elif retry_count >= max_retries:
    → error_handler
else:
    → next_node
```

---

## Session Continuity

**Across Turns:**
- **Turn 1:** "Where should I go for a beach vacation?"
  - Graph generates: `previous_candidates = ["Goa", "Varkala", "Munnar", ...]`
  - Saved in state after `save_and_end`

- **Turn 2:** "Tell me more about Goa"
  - Router detects: `is_detail_request=true`, `referenced_location="Goa"`
  - Routes to detail path (fast, no need to re-suggest)

---

## Logging & Observability

Each node logs:
```
[NodeName] Starting...
[NodeName] Operation X completed
[NodeName] Retry N/3: error message
[NodeName] Max retries exceeded
```

Example:
```
[Router] Processing user message: Where should I go?
[Router] Route: multi-agent, Detail request: False
[Location Suggester] Generating location candidates
[Location Suggester] Generated 5 candidates
[Weather Analyzer] Analyzing weather for candidates
[Critic] Validating and assessing candidates
[Critic] Validation complete. Status: All candidates are suitable
[Reply Narrator] Synthesizing final response
[Reply Narrator] Response synthesized
[Save & End] Finalizing conversation turn
```

---

## Configuration

**Default Values** (in `nodes.py`):
- `MAX_ITERATIONS = 10` — Hard limit on graph iterations
- `MAX_RETRIES_PER_NODE = 3` — Retries per node before failure

**Override in State:**
```python
state = {
    "max_iterations": 15,  # Custom limit
    "max_retries": 5,      # Custom retries
}
```

---

## Usage Example

```python
from graph import run_graph

# Turn 1: Recommendation
state = await run_graph(
    user_message="Where should I go for a beach vacation in June?",
    user_id="user_123",
    session_id="session_456",
    user_profile={"budget": "low", "travel_style": "adventure"}
)

# Turn 2: Follow-up Detail Request (uses previous_candidates)
state = await run_graph(
    user_message="Tell me more about Goa",
    user_id="user_123",
    session_id="session_456",
    user_profile={"budget": "low"},
    messages=state["messages"]  # Pass conversation history
)
```

---

## Troubleshooting

| Issue | Cause | Solution |
|-------|-------|----------|
| "Max iterations exceeded" | Infinite loop detected | Check for backward edges in graph |
| "Max retries exceeded" | Node repeatedly failing | Check agent logs for transient errors |
| Detail request doesn't work | Location name mismatch | Ensure router extracts exact location name |
| Long latency | All 4 multi-agent calls | Normal for recommendations; consider caching |

---

## Files

- `state.py` — AgentState TypedDict definition
- `nodes.py` — Node implementations (7 agents + error handler)
- `edges.py` — Conditional routing logic
- `graph.py` — Graph compilation and execution
- `__init__.py` — Package exports
