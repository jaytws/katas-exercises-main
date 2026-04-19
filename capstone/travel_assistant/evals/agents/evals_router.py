"""Router agent evaluation using pydantic_evals.

Tests the router agent's ability to correctly classify user intent and route to appropriate paths.
"""

import asyncio
from typing import Any
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import LLMJudge
from ...agents.router import route


async def evaluate_router(user_message: str, user_profile: dict = None) -> str:
    """
    Wrapper function to evaluate router agent.

    Args:
        user_message: User's input message
        user_profile: User's profile

    Returns:
        String representation of routing decision
    """
    session_context = "User is inquiring about travel. Classify intent and determine routing path."

    result = await route(
        user_message=user_message,
        user_profile=user_profile or {},
        session_context=session_context,
    )

    return f"use_short_path: {result.use_short_path}, is_detail_request: {result.is_detail_request}, referenced_location: {result.referenced_location or 'None'}, need_rag: {result.need_rag}"


# Define evaluation dataset
router_dataset = Dataset[str, str, Any](
    name="router_evals",
    cases=[
        Case(
            name="travel_recommendation_query",
            inputs="Where should I go for a beach vacation in October?",
            expected_output="use_short_path: False, is_detail_request: False, referenced_location: None, need_rag: True",
            metadata={"intent": "travel_recommendation", "type": "multi-agent"},
        ),
        Case(
            name="chitchat_greeting",
            inputs="Hi! How do you work?",
            expected_output="use_short_path: True, is_detail_request: False, referenced_location: None, need_rag: False",
            metadata={"intent": "chitchat", "type": "short-path"},
        ),
        Case(
            name="detail_request",
            inputs="Tell me more about Goa",
            expected_output="use_short_path: False, is_detail_request: True, referenced_location: Goa, need_rag: True",
            metadata={"intent": "detail_request", "type": "detail"},
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="Router should correctly classify user intent: travel recommendations → multi-agent (use_short_path=False), chitchat → short-path (use_short_path=True), location details → detail request (is_detail_request=True). Check that the output contains the expected flags.",
        ),
    ],
)


if __name__ == "__main__":
    # Convert async function to sync for dataset evaluation
    def evaluate_router_sync(user_message: str) -> str:
        return asyncio.run(evaluate_router(user_message))

    print("="*70)
    print("ROUTER AGENT EVALUATION")
    print("="*70)

    report = router_dataset.evaluate_sync(evaluate_router_sync)
    report.print(include_output=True, include_expected_output=True)
