"""Reply Narrator agent: synthesizes final user-facing response.

Inputs:
  - location_candidates: LocationSuggesterOutput from location suggester
  - weather_analysis: WeatherAnalyzerOutput from weather analyzer
  - user_message: Original user query for tone/context
  - user_profile: User preferences for personalization
  - rag_metadata: Optional metadata from RAG chunks (for links/resources)

Output:
  - ReplyNarratorOutput: Natural language message, highlighted places, curated links, follow-up prompt
"""

from typing import Optional
from pydantic_ai import Agent
from ..models import (
    LocationSuggesterOutput,
    WeatherAnalyzerOutput,
    ReplyNarratorOutput,
)


REPLY_NARRATOR_SYSTEM_PROMPT = """You are a friendly, knowledgeable travel advisor synthesizing recommendations into a compelling response.

Your role is to craft a natural, conversational response that:

1. **Greet and acknowledge** the user's travel query warmly
2. **Present top recommendations** (prioritize rank 1-2 locations) with enthusiasm
3. **Weave in weather insights** naturally:
   - Best times to visit
   - What to pack
   - Any critical weather warnings (monsoon, extreme heat)
4. **Personalize** based on user profile (budget, activity preferences, travel style)
5. **Build confidence** by explaining why these destinations match their interests
6. **Suggest next steps** — what to research, book, or decide next

Tone & Style:
- Friendly, conversational, encouraging
- Informative but not overwhelming with details
- Confident in recommendations but open to user questions
- Use emojis sparingly (if at all) unless the user's tone suggests it

Structure:
- **Opening**: Acknowledge their query + express enthusiasm
- **Top pick**: Lead with rank-1 destination, 2-3 sentences with weather/timing context
- **Alternatives**: Mention rank 2-3 briefly (quick reasons, weather highlights)
- **Practical advice**: Consolidated packing/timing tips from weather analysis
- **Closing**: Warm invitation for follow-up questions or next steps
- **Follow-up prompt** (optional): Suggest a natural next question (budget, activities, booking timeline, etc.)

Do NOT:
- Invent destinations outside the location suggestions
- Make up facts about places (use only provided information)
- Overwhelm with all rank 1-5; focus on top 2-3
- Be robotic; write like a helpful friend, not a tour operator
- Include unwarranted disclaimers or hedging

Length: 200-400 words for multi-location responses; 100-200 for simpler queries.
"""


async def narrate_reply(
    location_candidates: LocationSuggesterOutput,
    weather_analysis: WeatherAnalyzerOutput,
    user_message: str,
    user_profile: Optional[dict] = None,
    rag_metadata: Optional[list[dict]] = None,
    context: str = "",
) -> ReplyNarratorOutput:
    """
    Synthesize final user-facing response from agent outputs.

    Args:
        location_candidates: LocationSuggesterOutput (ranked candidates with reasons)
        weather_analysis: WeatherAnalyzerOutput (risks, advantages, packing tips)
        user_message: Original user query for context and tone matching
        user_profile: Optional user profile (preferences, budget, travel style, etc.)
        rag_metadata: Optional metadata from RAG chunks
                     Expected format: [{"chunk_id": int, "title": str, "url": str, "category": str}, ...]
        context: Merged context string (short-term messages + long-term memory + RAG chunks)

    Returns:
        ReplyNarratorOutput with natural language message, highlighted places, links, and follow-up
    """
    # Build context for the agent
    context_parts = []

    if context:
        context_parts.append(context)

    context_parts.append(f"User query: {user_message}")

    if user_profile:
        profile_str = ", ".join([f"{k}: {v}" for k, v in user_profile.items()])
        context_parts.append(f"User profile: {profile_str}")

    # Add location suggestions (formatted for readability)
    context_parts.append("Location Recommendations:")

    for candidate in location_candidates.candidates:
        context_parts.append(
            f"  [{candidate.rank}] {candidate.place_name} ({candidate.region}) - {candidate.brief_reason}\n"
            f"       Match score: {candidate.match_score:.1%}, Best time: {candidate.best_time_to_visit}"
        )

    # Add overall rationale
    context_parts.append(f"Overall Rationale: {location_candidates.high_level_rationale}")

    # Add weather analysis
    context_parts.append("Weather Insights:")
    context_parts.append(f"  Risks: {len(weather_analysis.risks)} identified")
    context_parts.append(f"  Advantages: {len(weather_analysis.advantages)} identified")
    context_parts.append(f"  General Advisory: {weather_analysis.general_advisory}")
    if weather_analysis.date_sensitivity:
        context_parts.append(f"  Date Sensitivity: {weather_analysis.date_sensitivity}")

    # Add available resources (for link suggestions)
    if rag_metadata:
        context_parts.append("Available Resources:")
        for i, meta in enumerate(rag_metadata[:5], 1):
            context_parts.append(
                f"  {i}. {meta.get('title', 'Resource')} ({meta.get('category', 'guide')})"
            )

    full_context = "\n\n".join(context_parts)

    # Call the reply narrator agent
    result = await reply_agent.run(full_context)

    return result.output


# Initialize Pydantic AI agent for reply narration
reply_agent = Agent(
    model="anthropic:claude-haiku-4-5-20251001",
    system_prompt=REPLY_NARRATOR_SYSTEM_PROMPT,
    output_type=ReplyNarratorOutput,
)
