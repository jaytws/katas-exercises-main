"""Location suggester agent evaluation using pydantic_evals.

Tests the location suggester agent's ability to recommend destinations based on preferences.
"""

import asyncio
from typing import Any
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import LLMJudge
from ...agents.location_suggester import suggest_locations


async def evaluate_location_suggester(user_message: str, user_profile: dict = None) -> str:
    """
    Wrapper function to evaluate location suggester agent.

    Args:
        user_message: User's input message
        user_profile: User's profile

    Returns:
        String representation of location suggestions
    """
    # Realistic RAG context from knowledge base about Indian destinations
    context = """Available destinations knowledge base:
- Goa: Coastal state with beaches, Portuguese heritage. Best Oct-March. Budget-friendly.
- Kerala: Backwaters and beaches. Scenic, relaxing. Best Nov-Feb. Moderate budget.
- Himalayas: Trekking, mountaineering. Alpine scenery. Best Jun-Sep. Variable budget.
- Munnar: Hill station with tea plantations and trekking. Best Sep-Mar. Budget-friendly.
- Rajasthan: Desert, palaces, culture. Best Oct-Mar. Moderate budget.
User preference matching available. Answer concisely with top 2-3 matches."""

    result = await suggest_locations(
        user_message=user_message,
        user_profile=user_profile or {},
        context=context,
    )

    suggestions = "\n".join([
        f"[{c.rank}] {c.place_name} ({c.region}) - Match: {c.match_score:.1%}, reason: {c.brief_reason}"
        for c in result.candidates
    ])

    return suggestions


# Define evaluation dataset
location_suggester_dataset = Dataset[str, str, Any](
    name="location_suggester_evals",
    cases=[
        Case(
            name="beach_vacation",
            inputs="I want a relaxing beach vacation in October with mid-range budget",
            expected_output="Kerala, Goa",  # Content check via LLM judge
            metadata={"intent": "beach", "profile": "relaxation"},
        ),
        Case(
            name="adventure_trip",
            inputs="Looking for an adventure trip with trekking and outdoor activities",
            expected_output="Rajasthan, Munnar",  # Content check via LLM judge
            metadata={"intent": "adventure", "profile": "active"},
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="Suggestions should match user preferences. For beach vacation: recommend beach destinations (Goa, Kerala, etc.) with October timing. For adventure: recommend trekking locations (Himalayas, Munnar, etc.)",
        ),
    ],
)


if __name__ == "__main__":
    # Convert async function to sync for dataset evaluation
    def evaluate_location_suggester_sync(user_message: str, user_profile: dict = None) -> str:
        return asyncio.run(evaluate_location_suggester(user_message, user_profile))

    print("="*70)
    print("LOCATION SUGGESTER AGENT EVALUATION (UNIT TEST)")
    print("="*70)

    def sync_wrapper(inputs: str) -> str:
        if "adventure" in inputs.lower():
            profile = {"travel_style": "adventure", "preferred_activities": "trekking"}
        else:
            profile = {"travel_style": "relaxation", "budget": "mid-range", "travel_dates": "October"}
        return evaluate_location_suggester_sync(inputs, profile)

    report = location_suggester_dataset.evaluate_sync(sync_wrapper)
    report.print(include_output=True, include_expected_output=True)
