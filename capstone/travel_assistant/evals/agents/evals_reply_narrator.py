"""Reply narrator agent evaluation using pydantic_evals.

Tests the reply narrator agent's ability to synthesize travel recommendations.
"""

import asyncio
from typing import Any
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import LLMJudge
from ...agents.reply_narrator import narrate_reply
from .conftest import (
    mock_location_candidates,
    mock_adventure_candidates,
    mock_weather_analysis_ideal,
    mock_weather_analysis_challenging,
)


async def evaluate_reply_narrator(
    user_message: str,
    location_candidates: Any,
    weather_analysis: Any,
    user_profile: dict = None,
) -> str:
    """
    Wrapper function to evaluate reply narrator agent with mocked data.

    Args:
        user_message: User's input message
        location_candidates: Mocked LocationSuggesterOutput
        weather_analysis: Mocked WeatherAnalyzerOutput
        user_profile: User's profile

    Returns:
        Narrated reply message
    """
    context = "Synthesize location recommendations naturally. Include why each matches user preferences, practical tips, budget guidance. Suggest follow-up questions. Answer concisely and engagingly."

    # Narrate with mocked inputs
    result = await narrate_reply(
        location_candidates=location_candidates,
        weather_analysis=weather_analysis,
        user_message=user_message,
        user_profile=user_profile or {},
        context=context,
    )

    return result.message


# Define evaluation dataset
reply_narrator_dataset = Dataset[str, str, Any](
    name="reply_narrator_evals",
    cases=[
        Case(
            name="multi_candidate",
            inputs="Where should I go for a beach vacation in October?",
            expected_output=None,  # Content check via LLM judge
            metadata={"intent": "beach", "profile": "relaxation"},
        ),
        Case(
            name="adventure_synthesis",
            inputs="I'm looking for an adventure trip with trekking",
            expected_output=None,  # Content check via LLM judge
            metadata={"intent": "adventure", "profile": "active"},
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="Response should naturally synthesize 2-3 top recommendations with clear explanations of why each matches user preferences. Should include practical tips, budget guidance, and suggest follow-up questions. Tone should be engaging and personalized.",
        ),
    ],
)


if __name__ == "__main__":
    # Convert async function to sync for dataset evaluation
    def evaluate_reply_narrator_sync(
        user_message: str,
        location_candidates: Any,
        weather_analysis: Any,
        user_profile: dict = None,
    ) -> str:
        return asyncio.run(
            evaluate_reply_narrator(user_message, location_candidates, weather_analysis, user_profile)
        )

    print("="*70)
    print("REPLY NARRATOR AGENT EVALUATION (UNIT TEST)")
    print("="*70)
    print("Note: Uses mocked location candidates and weather analysis fixtures")
    print("="*70)

    def sync_wrapper(inputs: str) -> str:
        if "adventure" in inputs.lower():
            location_candidates = mock_adventure_candidates()
            weather_analysis = mock_weather_analysis_challenging()
            profile = {"travel_style": "adventure", "budget": "budget-friendly"}
        else:
            location_candidates = mock_location_candidates()
            weather_analysis = mock_weather_analysis_ideal()
            profile = {"travel_style": "relaxation", "budget": "mid-range", "travel_dates": "October"}
        return evaluate_reply_narrator_sync(inputs, location_candidates, weather_analysis, profile)

    report = reply_narrator_dataset.evaluate_sync(sync_wrapper)
    report.print(include_output=True, include_expected_output=True)
