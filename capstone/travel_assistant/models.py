"""Pydantic models for agent structured outputs and graph state.

Shared schemas used by:
- Pydantic AI agents (inputs/outputs)
- LangGraph state and nodes
- API request/response bodies
"""

from typing import Optional
from pydantic import BaseModel, Field


class RouterOutput(BaseModel):
    """Router agent classification output."""

    use_short_path: bool = Field(
        description="If true, use lightweight short path; if false, use multi-agent path"
    )
    is_detail_request: bool = Field(
        default=False,
        description="If true, user is asking for details about a previously suggested location"
    )
    referenced_location: Optional[str] = Field(
        default=None,
        description="If detail request, which location is user asking about? (e.g., 'Goa', 'Munnar')"
    )
    need_rag: bool = Field(
        default=False, description="Whether RAG retrieval should be invoked"
    )
    need_memory_search: bool = Field(
        default=False, description="Whether long-term memory search should be invoked"
    )
    need_weather: bool = Field(
        default=False, description="Whether weather data is needed for reply"
    )
    reasoning: str = Field(
        description="Brief explanation of routing decision"
    )
    user_intent: str = Field(
        description="Classified user intent (e.g., 'destination_recommendation', 'detail_request', 'general_chitchat', 'preference_update')"
    )


class LocationCandidate(BaseModel):
    """A single location candidate from the location suggester."""

    rank: int = Field(
        ge=1, le=5, description="Ranking priority (1=best match, 5=least preferred)"
    )
    place_name: str = Field(description="Name of the suggested place")
    region: str = Field(description="Region/state in India")
    brief_reason: str = Field(
        description="Why this place matches user preferences"
    )
    match_score: float = Field(
        ge=0.0, le=1.0, description="Confidence score for how well this matches user preferences (0.0-1.0)"
    )
    best_time_to_visit: Optional[str] = Field(
        default=None, description="Optimal season/months"
    )
    rag_chunk_ids: list[int] = Field(
        default_factory=list, description="RAG chunk IDs referenced for this suggestion"
    )


class LocationSuggesterOutput(BaseModel):
    """Location suggester agent output."""

    candidates: list[LocationCandidate] = Field(
        min_length=1, max_length=5, description="List of 1-5 suggested locations"
    )
    high_level_rationale: str = Field(
        description="Overall reasoning for suggestions based on user profile/preferences"
    )
    follow_up_question: Optional[str] = Field(
        default=None,
        description="Optional clarification question for user (e.g., 'Budget range?')"
    )


class WeatherRisk(BaseModel):
    """A weather-related risk or consideration for a location."""

    place_name: str = Field(description="Location name")
    risk_type: str = Field(
        description="Type of risk (e.g., 'high_heat', 'monsoon', 'cold')"
    )
    description: str = Field(description="Human-readable risk description")
    packing_tip: Optional[str] = Field(
        default=None, description="Recommendation (e.g., 'Bring light clothes and sunscreen')"
    )


class WeatherAdvantage(BaseModel):
    """A weather advantage or optimal window for a location."""

    place_name: str = Field(description="Location name")
    advantage: str = Field(
        description="Type of advantage (e.g., 'ideal_temperature', 'clear_skies')"
    )
    description: str = Field(description="Human-readable advantage description")


class WeatherAnalyzerOutput(BaseModel):
    """Weather analyzer agent output."""

    risks: list[WeatherRisk] = Field(
        default_factory=list, description="Weather-related risks for suggested places"
    )
    advantages: list[WeatherAdvantage] = Field(
        default_factory=list, description="Optimal weather windows/advantages"
    )
    general_advisory: str = Field(
        description="General packing and timing recommendations"
    )
    date_sensitivity: Optional[str] = Field(
        default=None,
        description="Notes on how critical specific dates/windows are (if applicable)"
    )


class ExternalLink(BaseModel):
    """A link to external travel resources."""

    title: str = Field(description="Link title/label")
    url: str = Field(description="URL (from RAG metadata)")
    context: str = Field(
        description="Why this link is relevant (e.g., 'Booking, Travel guide, Flight options')"
    )


class ReplyNarratorOutput(BaseModel):
    """Reply narrator agent output (final user-facing message)."""

    message: str = Field(
        description="Natural language, conversational reply to the user"
    )
    highlighted_places: list[str] = Field(
        default_factory=list, description="Key location names mentioned in message"
    )
    links: list[ExternalLink] = Field(
        default_factory=list, description="Curated external resources"
    )
    follow_up_prompt: Optional[str] = Field(
        default=None,
        description="Optional prompt to encourage further user interaction (e.g., 'Would you like to explore a specific location suggestion?')"
    )


class LocationDetailOutput(BaseModel):
    """Location detail agent output (deep-dive guide for a specific location)."""

    location: str = Field(
        description="Location name (e.g., 'Goa', 'Munnar')"
    )
    overview: str = Field(
        description="Comprehensive overview of the destination (history, vibe, best for whom)"
    )
    highlights: list[str] = Field(
        description="Top 5-7 things to do and see"
    )
    neighborhoods: list[str] = Field(
        default_factory=list,
        description="Best neighborhoods/areas to stay (if applicable)"
    )
    budget_breakdown: Optional[dict] = Field(
        default=None,
        description="Daily cost breakdown (e.g., {'accommodation': '$20-50', 'food': '$5-15', 'activities': '$10-30'})"
    )
    transport: str = Field(
        description="How to get around (local transport, taxis, public transit)"
    )
    best_time: str = Field(
        description="Best season/months to visit with weather context"
    )
    local_tips: list[str] = Field(
        default_factory=list,
        description="Insider tips and local customs"
    )
    links: list[ExternalLink] = Field(
        default_factory=list,
        description="Curated guides, booking sites, and travel resources"
    )
    follow_up_prompt: Optional[str] = Field(
        default=None,
        description="Optional follow-up question (e.g., 'Would you like to compare with another destination?')"
    )


class CandidateQuality(BaseModel):
    """Quality assessment for a single location candidate from critic agent."""

    place_name: str = Field(description="Location name")
    original_rank: int = Field(
        ge=1, le=5, description="Rank from location suggester"
    )
    adjusted_rank: int = Field(
        ge=1, le=5, description="Rank after quality assessment (may differ from original)"
    )
    quality_status: str = Field(
        description="Quality status (suitable, acceptable, risky, not_recommended)"
    )
    issues_identified: list[str] = Field(
        default_factory=list,
        description="Issues flagged by critic (e.g., 'Heavy monsoon in June', 'Extreme heat')"
    )
    severity_score: float = Field(
        ge=0.0, le=1.0, description="Overall severity of issues (0.0=no issues, 1.0=severe)"
    )
    assessment_note: str = Field(
        description="Brief explanation of quality assessment"
    )


class CriticOutput(BaseModel):
    """Critic agent output: validated and potentially re-ranked candidates."""

    reassessed_candidates: LocationSuggesterOutput = Field(
        description="Updated LocationSuggesterOutput with reassessed candidates and rationale"
    )
    quality_assessments: list[CandidateQuality] = Field(
        description="Quality assessment for each candidate"
    )
    validation_summary: str = Field(
        description="Overall validation result (e.g., 'All candidates are suitable' or 'Top 2 recommended, avoid rank 4-5')"
    )
    critic_guidance: str = Field(
        description="Critic's guidance on which candidates to prioritize based on weather/constraints"
    )
