"""Stub data for agent unit tests.

Provides reusable stubs for testing individual agents without calling other agents.
"""

from travel_assistant.models import (
    LocationSuggesterOutput,
    LocationCandidate,
    WeatherAnalyzerOutput,
    WeatherRisk,
    WeatherAdvantage,
    CriticOutput,
    LocationDetailOutput,
    ExternalLink,
    CandidateQuality,
)


# ===== Location Suggester Stubs =====

def mock_location_candidates():
    """Mock location candidates from suggester agent."""
    return LocationSuggesterOutput(
        candidates=[
            LocationCandidate(
                rank=1,
                place_name="Goa",
                region="Goa",
                brief_reason="Perfect beach destination with post-monsoon weather",
                match_score=0.95,
                best_time_to_visit="October-March",
                rag_chunk_ids=[1, 2],
            ),
            LocationCandidate(
                rank=2,
                place_name="Kerala",
                region="Kerala",
                brief_reason="Scenic beaches and backwaters, great for relaxation",
                match_score=0.88,
                best_time_to_visit="November-February",
                rag_chunk_ids=[3, 4],
            ),
        ],
        high_level_rationale="Beach destinations in India ideal for October travel with relaxation focus",
    )


def mock_adventure_candidates():
    """Mock adventure location candidates."""
    return LocationSuggesterOutput(
        candidates=[
            LocationCandidate(
                rank=1,
                place_name="Himalayas",
                region="Himachal Pradesh",
                brief_reason="Perfect for trekking and mountaineering",
                match_score=0.92,
                best_time_to_visit="June-September",
                rag_chunk_ids=[5, 6],
            ),
            LocationCandidate(
                rank=2,
                place_name="Munnar",
                region="Kerala",
                brief_reason="Hill station with scenic trekking routes",
                match_score=0.85,
                best_time_to_visit="September-March",
                rag_chunk_ids=[7, 8],
            ),
        ],
        high_level_rationale="Adventure destinations with trekking and outdoor activities",
    )


# ===== Weather Analyzer Stubs =====

def mock_weather_analysis_ideal():
    """Mock weather analysis for ideal conditions (Goa in October)."""
    return WeatherAnalyzerOutput(
        risks=[
            WeatherRisk(
                place_name="Goa",
                risk_type="Minor",
                description="Occasional brief showers possible",
            ),
        ],
        advantages=[
            WeatherAdvantage(
                place_name="Goa",
                advantage="ideal_temperature",
                description="Perfect post-monsoon weather with pleasant temperatures",
            ),
            WeatherAdvantage(
                place_name="Goa",
                advantage="clear_skies",
                description="Ideal humidity levels for beach activities",
            ),
        ],
        general_advisory="October is one of the best times to visit Goa with pleasant weather and clear skies",
        date_sensitivity="Highly suitable for October travel",
    )


def mock_weather_analysis_challenging():
    """Mock weather analysis for challenging conditions (Himalayas in January)."""
    return WeatherAnalyzerOutput(
        risks=[
            WeatherRisk(
                place_name="Himalayas",
                risk_type="High",
                description="Heavy snow and extreme cold temperatures",
            ),
            WeatherRisk(
                place_name="Himalayas",
                risk_type="High",
                description="Mountain passes may be closed due to snow",
            ),
            WeatherRisk(
                place_name="Himalayas",
                risk_type="Medium",
                description="Altitude sickness risk",
            ),
        ],
        advantages=[
            WeatherAdvantage(
                place_name="Himalayas",
                advantage="scenic_beauty",
                description="Stunning snow-covered landscapes",
            ),
        ],
        general_advisory="January is winter season in Himalayas. Only suitable for experienced winter trekkers with proper gear",
        date_sensitivity="Not recommended for regular trekking due to harsh weather",
    )


# ===== Critic Stubs =====

def mock_critic_output_valid():
    """Mock critic output for valid candidate rankings."""
    return CriticOutput(
        reassessed_candidates=LocationSuggesterOutput(
            candidates=[
                LocationCandidate(
                    rank=1,
                    place_name="Goa",
                    region="Goa",
                    brief_reason="Best match for beach relaxation in October",
                    match_score=0.95,
                    best_time_to_visit="October-March",
                    rag_chunk_ids=[1, 2],
                ),
                LocationCandidate(
                    rank=2,
                    place_name="Kerala",
                    region="Kerala",
                    brief_reason="Strong alternative with excellent weather",
                    match_score=0.88,
                    best_time_to_visit="November-February",
                    rag_chunk_ids=[3, 4],
                ),
            ],
            high_level_rationale="Rankings validated and confirmed",
        ),
        quality_assessments=[
            CandidateQuality(
                place_name="Goa",
                original_rank=1,
                adjusted_rank=1,
                quality_status="suitable",
                issues_identified=[],
                severity_score=0.0,
                assessment_note="Excellent match for beach relaxation with favorable October weather",
            ),
            CandidateQuality(
                place_name="Kerala",
                original_rank=2,
                adjusted_rank=2,
                quality_status="suitable",
                issues_identified=[],
                severity_score=0.0,
                assessment_note="Strong alternative with equally favorable conditions",
            ),
        ],
        validation_summary="All candidates valid and appropriate for user preferences",
        critic_guidance="Both Goa and Kerala are excellent choices. Goa has slightly better overall match.",
    )


# ===== Location Detail Stubs =====

def mock_location_detail_goa():
    """Mock detailed location information for Goa."""
    return LocationDetailOutput(
        location="Goa",
        overview="Goa is a coastal state in western India known for its beaches, Portuguese heritage, and vibrant culture",
        highlights=["Baga Beach", "Colva Beach", "Spice plantations", "Portuguese forts", "Churches"],
        neighborhoods=["North Goa", "South Goa", "Old Goa"],
        budget_breakdown={"accommodation": "moderate", "food": "low", "activities": "moderate"},
        transport="Buses, taxis, scooter rentals available",
        best_time="October-March",
        local_tips=["Visit during beach season", "Try local seafood", "Explore Portuguese architecture"],
        links=[
            ExternalLink(title="Goa Travel Guide", url="example.com/goa", context="comprehensive guide"),
            ExternalLink(title="Beach Information", url="example.com/goa-beaches", context="beach details"),
        ],
    )


def mock_location_detail_himalayas():
    """Mock detailed location information for Himalayas."""
    return LocationDetailOutput(
        location="Himalayas",
        overview="The Himalayas are the world's highest mountain range offering world-class trekking and mountaineering",
        highlights=["Trekking routes", "Mountain peaks", "Alpine meadows", "Buddhist monasteries", "Wildlife"],
        neighborhoods=["Himachal Pradesh", "Uttarakhand", "Sikkim"],
        budget_breakdown={"accommodation": "low", "food": "low", "activities": "moderate"},
        transport="Local buses, guides, and porters available",
        best_time="June-September",
        local_tips=["Hire experienced guides", "Acclimatize properly", "Pack weather-appropriate gear"],
        links=[
            ExternalLink(title="Himalayan Trekking Guide", url="example.com/himalaya", context="trekking routes"),
            ExternalLink(title="Mountain Safety Tips", url="example.com/safety", context="safety guidelines"),
        ],
    )
