"""Build enriched context for memory search and agent prompts.

Combines short-term (conversation), medium-term (profile),
and long-term (Mem0) memory into a single enriched query.
"""


def build_enriched_memory_query(
    user_message: str,
    conversation_history: list,
    user_profile: dict,
) -> str:
    """
    Build enriched query for Mem0 search.

    Combines user message + last 5 messages + profile context
    for better semantic matching of long-term memories.

    Args:
        user_message: Current user query
        conversation_history: Full conversation (client maintains)
        user_profile: User's preferences/constraints

    Returns:
        Enriched query string for Mem0
    """
    parts = []

    # Recent conversation context (last 5)
    recent = conversation_history[-5:] if conversation_history else []
    if recent:
        parts.append("Recent conversation:")
        for msg in recent:
            role = msg.get("role", "").upper()
            content = msg.get("content", "")[:100]
            parts.append(f"  {role}: {content}")

    # Current query
    parts.append(f"\nCurrent question: {user_message}")

    # User preferences
    if user_profile:
        prefs = []
        for key, val in user_profile.items():
            if val:  # Only include non-empty values
                prefs.append(f"{key}={val}")
        if prefs:
            parts.append(f"\nUser context: {', '.join(prefs)}")

    return "\n".join(parts)
