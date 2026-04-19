"""Preferences form rendering for the Streamlit app."""

import streamlit as st
from typing import Dict

TRAVEL_STYLES = ["adventure", "relaxation", "cultural", "budget"]
BUDGET_OPTIONS = ["budget", "mid-range", "luxury"]
REGION_OPTIONS = [
    "Goa",
    "Kerala",
    "Rajasthan",
    "Himalayas",
    "North East",
    "Ladakh",
    "Tamil Nadu",
    "Karnataka",
    "Maharashtra",
    "Uttarakhand",
]
INTEREST_OPTIONS = [
    "beaches",
    "trekking",
    "food",
    "history",
    "wildlife",
    "yoga",
    "backpacking",
    "photography",
    "festivals",
]


def render_preferences_form(
    current: Dict = None,
    key_prefix: str = "pref",
) -> Dict:
    """
    Render preference selection form widgets.

    Args:
        current: Current preferences dict with keys:
                 travel_style, budget, preferred_regions, interests
        key_prefix: Prefix for Streamlit widget keys (to avoid collisions)

    Returns:
        Updated preferences dict with same structure
    """
    if current is None:
        current = {}

    # Travel Style
    travel_style = st.selectbox(
        "Travel Style",
        TRAVEL_STYLES,
        index=TRAVEL_STYLES.index(current.get("travel_style", "relaxation")),
        key=f"{key_prefix}_style",
    )

    # Budget
    budget = st.selectbox(
        "Budget",
        BUDGET_OPTIONS,
        index=BUDGET_OPTIONS.index(current.get("budget", "mid-range")),
        key=f"{key_prefix}_budget",
    )

    # Preferred Regions
    preferred_regions = st.multiselect(
        "Preferred Regions",
        REGION_OPTIONS,
        default=current.get("preferred_regions", []),
        key=f"{key_prefix}_regions",
    )

    # Interests
    interests = st.multiselect(
        "Interests",
        INTEREST_OPTIONS,
        default=current.get("interests", []),
        key=f"{key_prefix}_interests",
    )

    return {
        "travel_style": travel_style,
        "budget": budget,
        "preferred_regions": preferred_regions,
        "interests": interests,
    }
