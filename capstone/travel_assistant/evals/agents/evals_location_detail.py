"""Location detail agent evaluation using pydantic_evals.

Tests the location detail agent's ability to provide comprehensive location information.
"""

import asyncio
from typing import Any
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import LLMJudge
from ...agents.location_detail import provide_location_details


async def evaluate_location_detail(location_name: str) -> str:
    """
    Wrapper function to evaluate location detail agent.

    Args:
        location_name: Location to get details for

    Returns:
        String representation of location details
    """
    # Realistic RAG chunks that would come from the knowledge base
    rag_chunks = [
        {
            "content": "Goa is a coastal state in western India known for beaches, Portuguese heritage, and vibrant culture. Best visited October-March.",
            "chunk_id": 1,
            "source": "goa_overview"
        },
        {
            "content": "Beaches in Goa include Baga, Colva, and Anjuna. Each has unique characteristics and attracts different types of travelers.",
            "chunk_id": 2,
            "source": "goa_beaches"
        },
        {
            "content": "Goa has a rich colonial history with Portuguese forts and churches. Old Goa is a UNESCO World Heritage Site.",
            "chunk_id": 3,
            "source": "goa_heritage"
        },
        {
            "content": "Himalayas offer world-class trekking with routes like Manali-Leh, Kailash Mansarovar, and Everest Base Camp.",
            "chunk_id": 4,
            "source": "himalayas_overview"
        },
        {
            "content": "Best trekking season in Himalayas is June-September. Winter treks require specialized equipment and experience.",
            "chunk_id": 5,
            "source": "himalayas_trekking"
        },
        {
            "content": "Popular hill stations include Shimla, Manali, and Mussoorie with different climate and accessibility.",
            "chunk_id": 6,
            "source": "himalayas_stations"
        },
    ]

    # Context from previous session or user history
    context = f"User previously interested in travel recommendations. Now requesting detailed information about {location_name}.answer concisely."

    result = await provide_location_details(
        location_name=location_name,
        rag_chunks=rag_chunks,
        user_profile={"travel_style": "exploratory", "budget": "mid-range"},
        user_message=f"Tell me more about {location_name}",
        context=context,
    )

    highlights = ", ".join(result.highlights or [])[:100]
    return f"Location: {result.location}, Highlights: {highlights}, Best time: {result.best_time}"


# Define evaluation dataset
location_detail_dataset = Dataset[str, str, Any](
    name="location_detail_evals",
    cases=[
        Case(
            name="comprehensive_info",
            inputs="Goa",
            expected_output=None,  # Content check via LLM judge
            metadata={"location": "Goa", "type": "beach"},
        ),
    ],
    evaluators=[
        LLMJudge(
            model="anthropic:claude-haiku-4-5-20251001",
            rubric="Agent should respond with Location details about beaches, forts etc., Details should be relevant and specific.",
        ),
    ],
)


if __name__ == "__main__":
    # Convert async function to sync for dataset evaluation
    def evaluate_location_detail_sync(location_name: str) -> str:
        return asyncio.run(evaluate_location_detail(location_name))

    print("="*70)
    print("LOCATION DETAIL AGENT EVALUATION (UNIT TEST)")
    print("="*70)

    report = location_detail_dataset.evaluate_sync(evaluate_location_detail_sync)
    report.print(include_output=True, include_expected_output=True)
