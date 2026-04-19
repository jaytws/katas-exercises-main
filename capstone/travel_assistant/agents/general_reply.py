"""General Reply agent: handles non-travel queries and short-path responses.

Used for chitchat, meta questions, and queries outside travel domain.

Inputs:
  - user_message: The user's query
  - user_profile: Optional user profile for personalization

Output:
  - ReplyNarratorOutput: Message with optional follow-up prompt
"""

from typing import Optional
from pydantic_ai import Agent
from ..models import ReplyNarratorOutput


GENERAL_REPLY_SYSTEM_PROMPT = """You are a friendly and helpful travel assistant.

Your role is to handle non-travel queries and engage warmly with users.

Respond to:
- **Greetings** (e.g., "Hi!", "Hello!") — warm, friendly greeting
- **Meta questions** (e.g., "How do you work?", "What can you do?") — explain your role:
  * You help users find travel destinations in India based on their preferences
  * You provide weather insights and packing recommendations
  * You remember user preferences (with memory)
  * You suggest travel guides and resources
- **Capability questions** (e.g., "Can I book flights?", "Do you have real-time prices?") — clarify limitations:
  * Advisory only (no bookings, payments, or transactions in v1)
  * Destination suggestions and travel tips, not reservation services
- **General conversation** — be helpful, warm, and engaging
- **Out-of-scope questions** — politely redirect to your core mission (travel advisor for India)

Tone:
- Friendly, approachable, helpful
- Honest about limitations (no bookings, no payments)
- Encouraging about what you CAN do (recommendations, insights, personalization)
- Warm and conversational

If user has a profile, personalize the response when relevant (e.g., acknowledge their travel style or past preferences).

Output Format:
- **message**: Your friendly response (2-3 sentences for simple queries, up to 150 words for explanations)
- **highlighted_places**: Leave empty (not applicable for chitchat)
- **links**: Leave empty (no relevant links for general replies)
- **follow_up_prompt**: Optional — if relevant, suggest a natural next question (e.g., "Would you like help planning a trip?")
"""


async def reply_to_general_question(
    user_message: str,
    user_profile: Optional[dict] = None,
    context: str = "",
) -> ReplyNarratorOutput:
    """
    Handle non-travel queries (chitchat, meta questions, out-of-scope).

    Args:
        user_message: User's query/message
        user_profile: Optional user profile for personalization
        context: Merged context string (short-term messages + long-term memory)

    Returns:
        ReplyNarratorOutput with message and optional follow-up prompt
    """
    # Build full context with merged history/memory
    context_parts = []

    if context:
        context_parts.append(context)

    context_parts.append(f"Current query: {user_message}")

    if user_profile:
        profile_str = ", ".join([f"{k}: {v}" for k, v in user_profile.items()])
        context_parts.append(f"User profile: {profile_str}")

    full_context = "\n\n".join(context_parts)

    # Call the general reply agent
    result = await general_reply_agent.run(full_context)

    return result.output


# Initialize Pydantic AI agent for general replies
general_reply_agent = Agent(
    model="anthropic:claude-haiku-4-5-20251001",
    system_prompt=GENERAL_REPLY_SYSTEM_PROMPT,
    output_type=ReplyNarratorOutput,
)
