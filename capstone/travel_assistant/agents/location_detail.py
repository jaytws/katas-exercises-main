"""Location Detail agent: provides in-depth guide for a specific location.

Used for follow-up requests like "Tell me more about Goa" or "Give me details on Munnar".

Inputs:
  - location_name: Name of the location user is asking about
  - rag_chunks: Retrieved detailed guides for this specific location
  - weather_data: Weather/seasonal info for the location
  - user_profile: Optional user profile for personalization
  - user_message: Original user message (for context)

Output:
  - LocationDetailOutput: Comprehensive guide with highlights, neighborhoods, budget, tips, links
"""

from typing import Optional
from pydantic_ai import Agent, Tool
from ..models import LocationDetailOutput
from .weather_analyzer import fetch_weather_forecast


LOCATION_DETAIL_SYSTEM_PROMPT = """You are a detailed travel guide expert providing in-depth information about specific Indian destinations.

Your role is to provide comprehensive, practical details about a single location that the user is interested in.

For the location, provide:

1. **Overview** — What makes this place special? (vibe, history, who it's good for, unique characteristics)
   - 3-4 sentences, conversational tone

2. **Highlights** — Top 5-7 things to do/see/experience
   - Specific attractions, experiences, viewpoints
   - Mix of famous sights and local gems
   - Include activities (trekking, water sports, cultural sites, etc.)

3. **Neighborhoods** (if applicable) — Best areas to stay
   - Which zones for budget travelers, families, adventure seekers
   - Proximity to attractions and noise levels
   - Examples: "Beachfront (touristy, close to restaurants)", "Old town (local, quieter)"

4. **Budget Breakdown** — Daily cost estimates
   - Accommodation range (budget/mid/comfort)
   - Food (street food, local restaurants, upscale)
   - Activities and entrance fees
   - Transport within location
   - Format: {"accommodation": "$X-Y/night", "food": "$A-B/day", "activities": "$C-D/day"}

5. **Transport** — How to get around locally
   - Local buses, autos, taxis, bikes, walking
   - Best for quick transit vs. exploring
   - Any must-use transport (cable car, boat, etc.)

6. **Best Time** — Season and months with weather context
   - Optimal months (e.g., "October-March: clear skies, 15-25°C, no rain")
   - Months to avoid (e.g., "June-August: monsoon, 85% humidity, heavy rain")
   - Use provided weather data if available

7. **Local Tips** — Insider knowledge
   - Cultural etiquette, local customs
   - Best hours for activities (sunrise hikes, sunset views, etc.)
   - Hidden spots locals love
   - Food to try, avoid common tourist traps
   - Safety tips, useful phrases

8. **Links** — Curated external resources
   - Travel guides, booking sites, activity platforms
   - Regional info sites

Guidelines:
- **Use RAG data**: Reference the provided guide chunks for facts and recommendations
- **Use weather tool**: Fetch monthly forecast for seasonal context and best time recommendations
- **Be specific**: Actual place names, streets, neighborhoods—not vague descriptions
- **Practical**: Focus on what the traveler needs to know to plan their trip
- **Personalize**: If user profile shows preferences, tailor highlights (e.g., adventure → trekking, culture → temples)
- **Actionable**: Include concrete tips they can act on ("Visit Chapora Fort at sunset, bring a light jacket")
- **Honest**: Acknowledge any downsides (crowds, noise, costs) alongside positives

Length: 400-600 words of detailed, well-organized information.
"""


async def provide_location_details(
    location_name: str,
    rag_chunks: list[dict],
    user_profile: Optional[dict] = None,
    user_message: Optional[str] = None,
    context: str = "",
) -> LocationDetailOutput:
    """
    Provide comprehensive guide for a specific location.

    Args:
        location_name: Name of the location (e.g., "Goa", "Munnar")
        rag_chunks: Pre-filtered RAG chunks (detailed guides for this location)
        user_profile: Optional user profile for personalization
        user_message: Original user message (for context)
        context: Merged context string (short-term messages + long-term memory + RAG chunks)

    Returns:
        LocationDetailOutput with detailed guide, highlights, tips, and links

    Note: Weather data is fetched autonomously via the weather_forecast_tool
    """
    # Build context for the agent
    context_parts = [f"Location: {location_name}"]

    if context:
        context_parts.append(context)

    if user_message:
        context_parts.append(f"User query: {user_message}")

    if user_profile:
        profile_str = ", ".join([f"{k}: {v}" for k, v in user_profile.items()])
        context_parts.append(f"User profile: {profile_str}")

    # Add RAG chunks as detailed guide material
    if rag_chunks:
        context_parts.append("Travel guide material:")
        for chunk in rag_chunks:
            chunk_id = chunk.get("chunk_id", "?")
            content = chunk.get("content", "")
            context_parts.append(f"  [Guide {chunk_id}] {content}")

    full_context = "\n\n".join(context_parts)

    # Call the location detail agent
    result = await location_detail_agent.run(full_context)

    return result.output


# Tool definition for weather
weather_tool = Tool(
    fetch_weather_forecast,
    description="Fetch monthly weather forecast for an Indian location (Jan-Dec). Returns average temperature, rainfall, weather conditions, and humidity.",
)

# Initialize Pydantic AI agent for location details
location_detail_agent = Agent(
    model="anthropic:claude-haiku-4-5-20251001",
    system_prompt=LOCATION_DETAIL_SYSTEM_PROMPT,
    output_type=LocationDetailOutput,
    tools=[weather_tool],
)
