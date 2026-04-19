"""Weather analyzer agent evaluation using pydantic_evals.

UNIT TEST: Tests weather analyzer agent with mocked location candidates.
The agent's tools (fetch_weather_forecast) return mock data, keeping tests fast.
"""

import asyncio
from typing import Any
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import LLMJudge
from ...agents.weather_analyzer import analyze_weather
from .conftest import (
    mock_location_candidates,
    mock_adventure_candidates,
)


async def evaluate_weather_analyzer(
    user_message: str,
    candidates: Any,
    travel_dates: str = None,
) -> str:
    """
    Evaluate weather analyzer agent with mocked location candidates.
    Tools use mocked data internally, keeping execution fast.

    Args:
        user_message: User's input message
        candidates: Mocked LocationSuggesterOutput
        travel_dates: Preferred travel dates

    Returns:
        String representation of weather analysis
    """
    # Context for agent reasoning
    context = "Analyze weather risks and advantages for each location. Answer concisely."

    result = await analyze_weather(
        location_candidates=candidates,
        user_message=user_message,
        travel_dates=travel_dates,
        context=context,
    )

    return f"Risks: {len(result.risks)}, Advantages: {len(result.advantages)}, Advisory: {result.general_advisory[:100]}"


# Define evaluation dataset
weather_analyzer_dataset = Dataset[str, str, Any](
    name="weather_analyzer_evals",
    cases=[
        Case(
            name="ideal_conditions",
            inputs="Beach vacation in October",
            expected_output="Goa and Kerala is ideal for beach vacation in October",  # Content check via LLM judge
            metadata={"location": "Goa", "month": "October", "condition": "ideal"},
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="Weather analysis should identify location and month. Advisory should provide clear guidance on weather suitability.",
        ),
    ],
)


if __name__ == "__main__":
    # Convert async function to sync for dataset evaluation
    def evaluate_weather_analyzer_sync(user_message: str, candidates: Any, travel_dates: str = None) -> str:
        return asyncio.run(evaluate_weather_analyzer(user_message, candidates, travel_dates))

    print("="*70)
    print("WEATHER ANALYZER AGENT EVALUATION (UNIT TEST)")
    print("="*70)
    print("Note: Uses mocked location candidates. Agent tools return mock data.")
    print("="*70)

    def sync_wrapper(inputs: str) -> str:
        if "mountain" in inputs.lower() or "january" in inputs.lower():
            candidates = mock_adventure_candidates()
            travel_dates = "January"
        else:
            candidates = mock_location_candidates()
            travel_dates = "October"
        return evaluate_weather_analyzer_sync(inputs, candidates, travel_dates)

    report = weather_analyzer_dataset.evaluate_sync(sync_wrapper)
    report.print(include_output=True, include_expected_output=True)
