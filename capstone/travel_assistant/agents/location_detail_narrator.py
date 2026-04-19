"""Location Detail Narrator agent: synthesizes detailed location response.

Inputs:
  - location_details: LocationDetailOutput from location detail agent
  - user_message: Original user query for context
  - user_profile: User preferences for personalization

Output:
  - ReplyNarratorOutput: Natural language message with curated links and follow-up prompt
"""

from typing import Optional
from pydantic_ai import Agent
from ..models import (
    LocationDetailOutput,
    ReplyNarratorOutput,
)


LOCATION_DETAIL_NARRATOR_SYSTEM_PROMPT = """You are a friendly travel guide synthesizing a detailed location response.

Your role is to craft a natural, engaging response that presents in-depth information about a specific destination.

Structure your response to cover:

1. **Opening**: Acknowledge the user's interest in this destination
2. **Overview**: Present the destination's essence (history, vibe, best for whom) in engaging language
3. **Highlights**: Showcase 3-5 must-see attractions or experiences
4. **Neighborhoods**: If applicable, recommend where to stay
5. **Practical Info**: Budget breakdown, local transport, best time to visit
6. **Insider Tips**: Share local customs and off-the-beaten-path recommendations
7. **Closing**: Warm invitation for follow-up questions or next steps

Tone & Style:
- Friendly, knowledgeable, encouraging
- Written like a travel advisor sharing their expertise
- Conversational but informative
- Use concrete details to build excitement

Do NOT:
- Make up facts; use only provided information
- Be overly formal or robotic
- Overwhelm with too much detail at once
- Invent attractions or neighborhoods not mentioned

Length: 300-500 words for comprehensive guides.
"""


async def narrate_location_detail(
    location_details: LocationDetailOutput,
    user_message: str,
    user_profile: Optional[dict] = None,
    context: str = "",
) -> ReplyNarratorOutput:
    """
    Synthesize detailed location information into engaging user response.

    Args:
        location_details: LocationDetailOutput from location detail agent
        user_message: Original user query for context
        user_profile: Optional user profile (preferences, budget, travel style, etc.)
        context: Merged context string (short-term messages + long-term memory + RAG chunks)

    Returns:
        ReplyNarratorOutput with natural language message, highlighted places, and follow-up
    """
    # Build context for the agent
    context_parts = []

    if context:
        context_parts.append(context)

    context_parts.append(f"User query: {user_message}")

    if user_profile:
        profile_str = ", ".join([f"{k}: {v}" for k, v in user_profile.items()])
        context_parts.append(f"User profile: {profile_str}")

    # Add location details
    context_parts.append("Location Details:")
    context_parts.append(f"Location: {location_details.location}")
    context_parts.append(f"Overview: {location_details.overview}")

    if location_details.highlights:
        context_parts.append(f"Highlights: {', '.join(location_details.highlights)}")

    if location_details.neighborhoods:
        context_parts.append(f"Best neighborhoods: {', '.join(location_details.neighborhoods)}")

    if location_details.budget_breakdown:
        budget_str = ", ".join(f"{k}: {v}" for k, v in location_details.budget_breakdown.items())
        context_parts.append(f"Budget breakdown: {budget_str}")

    context_parts.append(f"Transport: {location_details.transport}")
    context_parts.append(f"Best time to visit: {location_details.best_time}")

    if location_details.local_tips:
        context_parts.append(f"Local tips: {', '.join(location_details.local_tips)}")

    if location_details.links:
        context_parts.append("Available Resources:")
        for i, link in enumerate(location_details.links[:5], 1):
            context_parts.append(f"  {i}. {link.title} ({link.context})")

    full_context = "\n\n".join(context_parts)

    # Call the location detail narrator agent
    result = await location_detail_narrator_agent.run(full_context)

    return result.output


# Initialize Pydantic AI agent for location detail narration
location_detail_narrator_agent = Agent(
    model="anthropic:claude-haiku-4-5-20251001",
    system_prompt=LOCATION_DETAIL_NARRATOR_SYSTEM_PROMPT,
    output_type=ReplyNarratorOutput,
)
