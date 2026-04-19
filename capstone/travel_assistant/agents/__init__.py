"""Travel assistant agents package.

Pydantic AI agents for multi-agent orchestration:
- Router: classifies user intent and routes to appropriate path
- General Reply: handles non-travel queries (short path)
- Location Suggester: proposes travel destinations
- Weather Analyzer: analyzes weather for suggested locations
- Critic: validates and re-ranks candidates based on weather risks
- Location Detail: provides in-depth guide for follow-up requests
- Reply Narrator: synthesizes final user-facing response
"""

from .router import router_agent
from .general_reply import general_reply_agent
from .location_suggester import location_agent
from .weather_analyzer import weather_agent
from .critic import critic_agent
from .location_detail import location_detail_agent
from .reply_narrator import reply_agent

__all__ = [
    "router_agent",
    "general_reply_agent",
    "location_agent",
    "weather_agent",
    "critic_agent",
    "location_detail_agent",
    "reply_agent",
]
