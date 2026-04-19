"""General reply agent evaluation using pydantic_evals.

Tests the general reply agent's ability to handle chitchat and meta-questions.
"""

import asyncio
from typing import Any
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import LLMJudge
from ...agents.general_reply import reply_to_general_question


async def evaluate_general_reply(user_message: str, user_profile: dict = None) -> str:
    """
    Wrapper function to evaluate general reply agent.

    Args:
        user_message: User's input message
        user_profile: User's profile

    Returns:
        Reply message
    """
    context = "You are a helpful travel assistant. Answer concisely and warmly."

    result = await reply_to_general_question(
        user_message=user_message,
        user_profile=user_profile or {},
        context=context,
    )

    return result.message


# Define evaluation dataset
general_reply_dataset = Dataset[str, str, Any](
    name="general_reply_evals",
    cases=[
        Case(
            name="greeting_response",
            inputs="Hello! Thanks for being available.",
            expected_output=None,  # Content check via LLM judge
            metadata={"intent": "greeting", "type": "chatbot"},
        ),
        Case(
            name="capability_question",
            inputs="Can you book flights for me?",
            expected_output=None,  # Content check via LLM judge
            metadata={"intent": "capability", "type": "clarification"},
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="Response should be warm and helpful. For greetings, acknowledge the user warmly. For capability questions, clarify that the system provides recommendations (not bookings) but can help with destination suggestions, weather insights, and travel tips.",
        ),
    ],
)


if __name__ == "__main__":
    # Convert async function to sync for dataset evaluation
    def evaluate_general_reply_sync(user_message: str) -> str:
        return asyncio.run(evaluate_general_reply(user_message))

    print("="*70)
    print("GENERAL REPLY AGENT EVALUATION")
    print("="*70)

    report = general_reply_dataset.evaluate_sync(evaluate_general_reply_sync)
    report.print(include_output=True, include_expected_output=True)
