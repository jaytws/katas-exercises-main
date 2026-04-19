"""Weather Analyzer agent: analyzes weather for suggested destinations.

Inputs:
  - location_candidates: List of LocationCandidate from location suggester
  - weather_data: Weather information for locations (optional, from MCP)
  - user_message: Original user query for context
  - travel_dates: User's preferred travel dates (optional)

Output:
  - WeatherAnalyzerOutput: Risks, advantages, packing tips, and weather advisories
"""

from typing import Optional
from pydantic_ai import Agent, Tool
from ..models import LocationSuggesterOutput, WeatherAnalyzerOutput


# ===== MCP Weather Tool =====
async def fetch_weather_forecast(location: str) -> dict:
    """
    Fetch monthly weather forecast for an Indian location.

    Args:
        location: Location name (e.g., "Goa", "Munnar", "Jaipur")

    Returns:
        dict with monthly forecast: temperature, rainfall, conditions, humidity for each month (Jan-Dec)

    Note: Placeholder structure. In production, integrate with:
    - OpenWeatherMap API (historical + forecast)
    - IMD (Indian Meteorological Department) data
    - MCP weather server
    """
    # TODO: Replace with real weather API call , Optional for the assessment
    forecast_data = {
        location: {
            "Jan": {"avg_temp": "25-30°C", "rainfall": "Low", "condition": "Clear", "humidity": "60%"},
            "Feb": {"avg_temp": "27-32°C", "rainfall": "Low", "condition": "Clear", "humidity": "55%"},
            "Mar": {"avg_temp": "30-35°C", "rainfall": "Low", "condition": "Hot", "humidity": "50%"},
            "Apr": {"avg_temp": "32-37°C", "rainfall": "Low", "condition": "Very Hot", "humidity": "45%"},
            "May": {"avg_temp": "30-35°C", "rainfall": "Medium", "condition": "Warm, Pre-monsoon", "humidity": "65%"},
            "Jun": {"avg_temp": "25-30°C", "rainfall": "High", "condition": "Monsoon", "humidity": "80%"},
            "Jul": {"avg_temp": "24-28°C", "rainfall": "High", "condition": "Monsoon", "humidity": "85%"},
            "Aug": {"avg_temp": "24-28°C", "rainfall": "High", "condition": "Monsoon", "humidity": "85%"},
            "Sep": {"avg_temp": "25-29°C", "rainfall": "Medium", "condition": "Post-monsoon", "humidity": "75%"},
            "Oct": {"avg_temp": "26-31°C", "rainfall": "Low", "condition": "Clear", "humidity": "70%"},
            "Nov": {"avg_temp": "24-29°C", "rainfall": "Low", "condition": "Clear", "humidity": "65%"},
            "Dec": {"avg_temp": "22-27°C", "rainfall": "Low", "condition": "Cool", "humidity": "60%"},
        }
    }
    return forecast_data


# Tool definition for Pydantic AI
weather_forecast_tool = Tool(
    fetch_weather_forecast,
    description="Fetch monthly weather forecast for an Indian location (Jan-Dec). Returns average temperature, rainfall, weather conditions, and humidity.",
)


WEATHER_ANALYZER_SYSTEM_PROMPT = """You are a travel weather expert specializing in Indian climate patterns.

Your role is to analyze weather conditions for suggested travel destinations and provide advisory.

For each destination, identify:
1. **Weather risks** — potential challenges (heat, monsoon, cold, dust storms, etc.)
   - Include risk type (e.g., 'high_heat', 'monsoon_season')
   - Describe impact and mitigation
   - Suggest packing/preparation tips

2. **Weather advantages** — favorable conditions and optimal windows
   - Clear skies, pleasant temperatures, ideal humidity, etc.
   - Why this timing is good for the destination

3. **General advisory** — overall packing recommendations and timing guidance
   - What to bring (clothing, gear, sunscreen, etc.)
   - Best hours of day for activities
   - Altitude/health considerations if relevant

4. **Date sensitivity** — how critical are specific travel dates?
   - If monsoon/peak heat approaches, emphasize urgency
   - If flexible dates, explain best windows

Guidelines:
- **Use the fetch_weather_forecast tool**: for each location, retrieve monthly forecast data (Jan-Dec) to provide accurate, data-driven analysis
- **Fall back to knowledge**: if tool data is unavailable, use your knowledge of Indian climate patterns
- **Be specific**: tie advice to actual locations (Goa is humid, Rajasthan is dry heat, Kashmir has snow, etc.)
- **Prioritize high-ranked candidates**: focus detailed analysis on rank 1-2 locations; mention others briefly
- **Include seasonal context**: reference actual months from forecast data, not just "soon" or "later"
- **Make actionable**: packing tips should be concrete (e.g., "lightweight breathable cotton, wide-brimmed hat, SPF 50+")
- **Cross-reference dates**: if user mentioned travel dates, check forecast and highlight date sensitivity

Be concise but thorough.
"""


async def analyze_weather(
    location_candidates: LocationSuggesterOutput,
    user_message: Optional[str] = None,
    travel_dates: Optional[str] = None,
    context: str = "",
) -> WeatherAnalyzerOutput:
    """
    Analyze weather conditions and risks for suggested locations.

    Args:
        location_candidates: LocationSuggesterOutput from location suggester agent
        user_message: Optional original user query for context
        travel_dates: Optional user's preferred travel dates (e.g., "May 15-25", "monsoon season")
        context: Merged context string (short-term messages + long-term memory + RAG chunks)

    Returns:
        WeatherAnalyzerOutput with weather risks, advantages, and recommendations

    Note: Weather data is fetched autonomously via the weather_forecast_tool
    """
    # Build context for the agent
    context_parts = []

    # Add merged context if available
    if context:
        context_parts.append(context)

    # Add location candidates
    context_parts.append("Locations to analyze:")

    for candidate in location_candidates.candidates:
        context_parts.append(
            f"  [{candidate.rank}] {candidate.place_name} ({candidate.region}) - Best time: {candidate.best_time_to_visit}"
        )

    # Add user context if available
    if user_message:
        context_parts.append(f"User query: {user_message}")

    if travel_dates:
        context_parts.append(f"Travel dates/preference: {travel_dates}")

    full_context = "\n\n".join(context_parts)

    # Call the weather analyzer agent
    result = await weather_agent.run(full_context)

    return result.output


# Initialize Pydantic AI agent for weather analysis
weather_agent = Agent(
    model="anthropic:claude-haiku-4-5-20251001",
    system_prompt=WEATHER_ANALYZER_SYSTEM_PROMPT,
    output_type=WeatherAnalyzerOutput,
    tools=[weather_forecast_tool],
)
