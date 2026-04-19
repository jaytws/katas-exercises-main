"""Critic agent evaluation using pydantic_evals.

Tests the critic agent's ability to validate and re-rank location candidates.
"""

import asyncio
from typing import Any
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import LLMJudge
from ...agents.critic import critique_candidates
from .conftest import (
    mock_location_candidates,
    mock_adventure_candidates,
    mock_weather_analysis_ideal,
    mock_weather_analysis_challenging,
)


async def evaluate_critic(
    user_message: str,
    candidates: Any,
    weather_analysis: Any,
    user_profile: dict = None,
) -> str:
    """
    Wrapper function to evaluate critic agent with mocked location candidates and weather analysis.

    Args:
        user_message: User's input message
        candidates: Mocked LocationSuggesterOutput
        weather_analysis: Mocked WeatherAnalyzerOutput
        user_profile: User's profile

    Returns:
        String representation of critic output
    """
    context = "Validate and re-rank location suggestions based on weather and user constraints. Identify conflicts and provide guidance. Answer concisely."

    # Critique with mocked inputs
    result = await critique_candidates(
        location_candidates=candidates,
        weather_analysis=weather_analysis,
        user_message=user_message,
        user_profile=user_profile or {},
        context=context,
    )

    return f"Validation: {result.validation_summary}, Reassessed: {len(result.reassessed_candidates.candidates)} candidates"


# Define evaluation dataset
critic_dataset = Dataset[str, str, Any](
    name="critic_evals",
    cases=[
        Case(
            name="valid_rankings",
            inputs="I want a relaxing beach vacation in October with mid-range budget",
            expected_output=None,  # Content check via LLM judge
            metadata={"intent": "beach", "profile": "relaxation"},
        ),
        Case(
            name="quality_gate",
            inputs="I need an exotic beach vacation in monsoon season with zero budget",
            expected_output=None,  # Content check via LLM judge
            metadata={"intent": "conflicting", "profile": "impossible"},
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="Critic should validate suggestions and provide clear guidance. For valid requests: maintain or improve ranking quality. For conflicting preferences: provide guidance on resolving conflicts. Output should show clear validation and reassessment.",
        ),
    ],
)


if __name__ == "__main__":
    # Convert async function to sync for dataset evaluation
    def evaluate_critic_sync(user_message: str, candidates: Any, weather_analysis: Any, user_profile: dict = None) -> str:
        return asyncio.run(evaluate_critic(user_message, candidates, weather_analysis, user_profile))

    print("="*70)
    print("CRITIC AGENT EVALUATION (UNIT TEST)")
    print("="*70)
    print("Note: Uses mocked LocationSuggesterOutput and WeatherAnalyzerOutput fixtures")
    print("="*70)

    def sync_wrapper(inputs: str) -> str:
        if "conflicting" in inputs.lower() or "monsoon" in inputs.lower():
            candidates = mock_adventure_candidates()
            weather_analysis = mock_weather_analysis_challenging()
            profile = {"travel_style": "luxury", "budget": "zero"}
        else:
            candidates = mock_location_candidates()
            weather_analysis = mock_weather_analysis_ideal()
            profile = {"travel_style": "relaxation", "budget": "mid-range", "travel_dates": "October"}
        return evaluate_critic_sync(inputs, candidates, weather_analysis, profile)

    report = critic_dataset.evaluate_sync(sync_wrapper)
    report.print(include_output=True, include_expected_output=True)
