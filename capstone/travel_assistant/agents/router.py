"""Router agent: classifies user intent and determines execution path.

The router decides whether to:
1. Use multi-agent path (location → weather → reply) with RAG/memory lookup
2. Use short path (direct lightweight reply for chitchat/meta questions)

Inputs:
  - user_message: The user's current message
  - user_profile: User preferences and profile (optional)
  - session_context: Last N messages for context (optional)

Output:
  - RouterOutput: Structured routing decision with flags for RAG, memory, weather
"""

from typing import Optional
from pydantic_ai import Agent
from ..models import RouterOutput


# System prompt for the router agent
ROUTER_SYSTEM_PROMPT = """You are a travel assistant router that classifies user messages to determine the best execution strategy.

Decision Tree:

1. **Is this a follow-up detail request?**
   - "Tell me more about Goa" (Goa was previously suggested)
   - "What's the budget for Munnar?" (Munnar was previously suggested)
   - "More details on Jaipur"
   → Set `is_detail_request=true`, `referenced_location="Goa"` (or the location)
   → `use_short_path=false`, `need_rag=true` (for detailed guides)
   → Other flags set as needed

2. **Is this a new travel recommendation request?**
   - "Where should I go for a beach vacation in summer?"
   - "Best hill station for my family?"
   - "Suggest places for hiking"
   → `is_detail_request=false`, `use_short_path=false`
   → Set `need_rag`, `need_weather`, `need_memory_search` as needed

3. **Is this chitchat or meta question?**
   - "Hi there!"
   - "How do you work?"
   - "Do you prefer mountains or beaches?"
   → `use_short_path=true`

For all paths, set:
- `need_rag`: true if asking about specific places, guides, tips, resources
- `need_memory_search`: true if referencing past trips or stated preferences
- `need_weather`: true if weather/timing/seasons are relevant
- `reasoning`: brief explanation of routing decision
- `user_intent`: classified intent (e.g., "destination_recommendation", "detail_request", "general_chitchat", "preference_update")

Examples:
- "Where should I go for a beach vacation in summer?" → use_short_path=false, is_detail_request=false, need_rag=true, need_weather=true
- "Tell me more about Goa" (follow-up) → use_short_path=false, is_detail_request=true, referenced_location="Goa", need_rag=true
- "What's the best time to visit Munnar?" (follow-up) → use_short_path=false, is_detail_request=true, referenced_location="Munnar", need_weather=true
- "Hi there!" → use_short_path=true
- "What was my favorite destination last year?" → use_short_path=false, is_detail_request=false, need_memory_search=true

Always be precise about user intent and detect follow-ups when a location from the previous conversation is mentioned.
"""

# Initialize Pydantic AI agent for routing
router_agent = Agent(
    model="anthropic:claude-haiku-4-5-20251001",
    system_prompt=ROUTER_SYSTEM_PROMPT,
    output_type=RouterOutput,
)

async def route(
    user_message: str,
    user_profile: Optional[dict] = None,
    session_context: Optional[str] = None,
) -> RouterOutput:
    """
    Route user message to appropriate execution path.

    Args:
        user_message: The user's current input
        user_profile: Optional user profile (preferences, location, etc.)
        session_context: Optional session context (last N messages)

    Returns:
        RouterOutput with routing flags and intent classification
    """
    # Build context for the router
    context_parts = [f"User message: {user_message}"]

    if user_profile:
        context_parts.append(f"User profile: {user_profile}")

    if session_context:
        context_parts.append(f"Session context: {session_context}")

    full_context = "\n".join(context_parts)

    # Call the router agent
    result = await router_agent.run(full_context)

    return result.output
