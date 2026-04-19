"""Location Suggester agent: proposes travel destinations based on user preferences.

Inputs:
  - user_message: The user's travel query
  - user_profile: User preferences, travel style, climate preferences, activities
  - rag_chunks: Retrieved travel guides/information (optional)
  - memories: User's long-term memory facts (optional)

Output:
  - LocationSuggesterOutput: 1-5 location candidates with reasoning and best visit times
"""

from typing import Optional
from pydantic_ai import Agent
from ..models import LocationSuggesterOutput, LocationCandidate


LOCATION_SUGGESTER_SYSTEM_PROMPT = """You are an expert travel advisor specializing in Indian destinations.

Your role is to suggest 1-5 travel destinations that match the user's preferences and query.

For each suggestion, provide:
1. **Rank** (1-5) — priority ranking where 1 is the best match for user preferences
2. **Place name** — specific location in India (e.g., "Goa", "Munnar", "Rajasthan")
3. **Region** — state/region (e.g., "Karnataka", "Kerala", "Rajasthan")
4. **Brief reason** — why this matches user preferences (consider climate, activities, budget, travel style)
5. **Match score** (0.0-1.0) — confidence score for how well this destination matches user preferences
6. **Best time to visit** — optimal season/months (e.g., "October-March", "June-August")
7. **RAG chunk IDs** — references to travel guide data that support this suggestion (if available)

Guidelines:
- **Ranking**: Rank candidates 1-5 based on match with user preferences; rank 1 is the strongest recommendation
- **Match score**: 0.9-1.0 for excellent matches, 0.7-0.8 for good matches, 0.5-0.6 for moderate matches
- **Specificity**: Suggest actual places, not vague regions
- **Constraints**: Consider user budget, timing, travel style (adventure, relaxation, cultural, etc.)
- **Leverage memory**: Use prior visits or stated preferences from user memory
- **Cross-reference RAG**: Cite travel guide chunk IDs supporting each suggestion
- **Diversity**: Offer variety (beach, mountain, cultural, adventure) in 1-5 options
- **Clarification**: Ask follow-up if critical info is missing (e.g., "Budget range?" or "How many days?")

Keep reasoning concise and actionable.
"""


async def suggest_locations(
    user_message: str,
    user_profile: Optional[dict] = None,
    context: str = "",
) -> LocationSuggesterOutput:
    """
    Suggest travel locations based on user input and context.

    Args:
        user_message: User's travel query/request
        user_profile: Optional user profile (preferences, budget, travel style, etc.)
        context: Merged context string (short-term messages + long-term memory + RAG chunks)

    Returns:
        LocationSuggesterOutput with suggested locations and reasoning
    """
    # Build full context for the agent
    context_parts = []

    if context:
        context_parts.append(context)

    context_parts.append(f"Current query: {user_message}")

    if user_profile:
        profile_str = ", ".join([f"{k}: {v}" for k, v in user_profile.items()])
        context_parts.append(f"User profile: {profile_str}")

    full_context = "\n\n".join(context_parts)

    # Call the location suggester agent
    result = await location_agent.run(full_context)

    return result.output


# Initialize Pydantic AI agent for location suggestions
location_agent = Agent(
    model="anthropic:claude-haiku-4-5-20251001",
    system_prompt=LOCATION_SUGGESTER_SYSTEM_PROMPT,
    output_type=LocationSuggesterOutput,
)
