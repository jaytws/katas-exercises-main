"""Critic agent: validates and re-ranks location candidates based on weather risks.

Acts as a quality gate between weather analyzer and reply narrator.

Inputs:
  - location_candidates: LocationSuggesterOutput from location suggester
  - weather_analysis: WeatherAnalyzerOutput from weather analyzer
  - user_message: Original user query
  - user_profile: User preferences and constraints
  - travel_dates: User's intended travel dates (optional)

Output:
  - CriticOutput: Reassessed candidates with quality flags, possibly re-ranked
"""

from typing import Optional
from pydantic_ai import Agent
from ..models import (
    LocationCandidate,
    LocationSuggesterOutput,
    WeatherAnalyzerOutput,
    CriticOutput,
)


CRITIC_SYSTEM_PROMPT = """You are a quality assurance expert for travel recommendations.

Your role is to critically review location suggestions against weather analysis to ensure they're suitable for the user's constraints and preferences.

Validation Criteria:

1. **Consistency Check**: Do weather insights align with "best time to visit"?
   - If best_time="October-March" but weather shows "June=monsoon", flag as risky for those months
   - If user mentioned specific dates, cross-check against weather risks/advantages

2. **Severity Assessment**: How severe are the weather issues?
   - `severity_score` 0.0-1.0: 0=none, 0.3=minor issues, 0.7=significant challenges, 1.0=unsuitable
   - Example: "Goa in June" = monsoon (heavy rain, humidity) = 0.6-0.7 severity

3. **Re-ranking**: Adjust ranks if weather creates major conflicts
   - Original rank 1 + major monsoon conflict = might drop to rank 2-3
   - Original rank 4 + excellent weather window = might improve to rank 2
   - Only re-rank if weather fundamentally changes suitability

4. **Quality Status**:
   - `suitable` (0.0-0.2 severity): Green light, no major concerns
   - `acceptable` (0.3-0.5 severity): OK, but user should know trade-offs
   - `risky` (0.6-0.8 severity): Significant challenges; highlight to user
   - `not_recommended` (0.9-1.0 severity): Major red flags; suggest alternatives

5. **Issues to Flag**:
   - Monsoon/heavy rain conflicts with user dates
   - Extreme heat/cold beyond user tolerance
   - Health/safety concerns (altitude sickness, malaria zones, etc.)
   - Accessibility issues (landslides in monsoon, flash floods, etc.)
   - Conflicts with user stated preferences (e.g., "avoids heat" but location is 40°C)

Guidelines:
- **Trust location suggester's ranking** initially; only adjust if weather is a game-changer
- **Consider user constraints**: If they said "avoid monsoon", Goa in June = not_recommended
- **Be honest**: Flag real issues, but don't be overly cautious (slight rain ≠ unsuitable)
- **Preserve diversity**: Don't eliminate all alternatives; offer a range with clear trade-offs
- **Actionable**: Each assessment should help user make informed decision

Output Format:
- **reassessed_candidates**: Return a LocationSuggesterOutput object containing:
  - `candidates`: List of reassessed LocationCandidate objects (re-rank if needed by updating `rank` field)
  - `high_level_rationale`: Updated rationale explaining your quality assessment and any re-ranking decisions
  - `follow_up_question`: Optional clarifying question (can be same as original or updated)
- **quality_assessments**: For each candidate, provide a CandidateQuality assessment with clear reasoning
- **validation_summary**: Overall validation result (e.g., "Top 2 are suitable; rank 3-5 have trade-offs")
- **critic_guidance**: Guide user on best choices given their constraints and weather analysis

Example assessments:
- Goa (Jan) → suitable, severity=0.1, "Perfect timing: clear skies, 25-30°C, humidity manageable"
- Goa (Jun) → risky, severity=0.7, "Monsoon season: heavy rain, 85% humidity, frequent landslides"
- Rajasthan (May) → risky, severity=0.8, "Extreme heat 40-45°C; high dehydration risk; not suitable unless heat-tolerant"
- Munnar (Jul) → acceptable, severity=0.4, "Monsoon beauty but frequent mist, muddy trails, some activities closed"
"""


async def critique_candidates(
    location_candidates: LocationSuggesterOutput,
    weather_analysis: WeatherAnalyzerOutput,
    user_message: str,
    user_profile: Optional[dict] = None,
    travel_dates: Optional[str] = None,
    context: str = "",
) -> CriticOutput:
    """
    Validate and potentially re-rank location candidates based on weather risks.

    Args:
        location_candidates: LocationSuggesterOutput from location suggester
        weather_analysis: WeatherAnalyzerOutput from weather analyzer
        user_message: Original user query for context
        user_profile: Optional user profile (constraints, preferences)
        travel_dates: Optional specific dates user mentioned (e.g., "June 15-25")
        context: Merged context string (short-term messages + long-term memory + RAG chunks)

    Returns:
        CriticOutput with reassessed candidates, quality flags, and guidance
    """
    # Build context for the critic agent
    context_parts = []

    if context:
        context_parts.append(context)

    context_parts.append(f"User query: {user_message}")

    if travel_dates:
        context_parts.append(f"Travel dates: {travel_dates}")

    if user_profile:
        profile_str = ", ".join([f"{k}: {v}" for k, v in user_profile.items()])
        context_parts.append(f"User profile (preferences/constraints): {profile_str}")

    # Add location candidates with original rankings
    context_parts.append("Location Candidates (from suggester):")

    for candidate in location_candidates.candidates:
        context_parts.append(
            f"  [{candidate.rank}] {candidate.place_name} ({candidate.region})"
            f"\n       Match score: {candidate.match_score:.1%}, Best time: {candidate.best_time_to_visit}"
        )

    context_parts.append(f"Suggester's overall rationale: {location_candidates.high_level_rationale}")

    # Add weather analysis
    context_parts.append("Weather Analysis:")
    context_parts.append(f"  Risks identified: {len(weather_analysis.risks)}")
    for risk in weather_analysis.risks[:3]:
        context_parts.append(f"    - {risk.place_name}: {risk.risk_type} ({risk.description})")

    context_parts.append(f"  Advantages identified: {len(weather_analysis.advantages)}")
    for adv in weather_analysis.advantages[:3]:
        context_parts.append(f"    + {adv.place_name}: {adv.advantage}")

    context_parts.append(f"  General advisory: {weather_analysis.general_advisory}")

    if weather_analysis.date_sensitivity:
        context_parts.append(f"  Date sensitivity: {weather_analysis.date_sensitivity}")

    full_context = "\n\n".join(context_parts)

    # Call the critic agent
    result = await critic_agent.run(full_context)

    return result.output


# Initialize Pydantic AI agent for critical review
critic_agent = Agent(
    model="anthropic:claude-haiku-4-5-20251001",
    system_prompt=CRITIC_SYSTEM_PROMPT,
    output_type=CriticOutput,
)
