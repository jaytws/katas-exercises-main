"""Chat interaction functions for the Streamlit app."""

import asyncio
import time
import logging
from typing import Dict, Any, List


from ..graph.graph import run_graph

logger = logging.getLogger(__name__)


def run_graph_sync(
    user_message: str,
    user_id: str,
    session_id: str,
    user_profile: Dict,
    messages: List[Dict],
) -> Dict:
    """
    Run the async graph from the synchronous Streamlit context.

    Uses asyncio.run() which is safe in Streamlit's main thread.

    Args:
        user_message: User's input message
        user_id: User ID (from logged-in user)
        session_id: Current session UUID
        user_profile: Travel preferences dict
        messages: Prior conversation messages in LangGraph format

    Returns:
        Final graph state dict with keys: reply, messages, error, etc.
    """
    try:
        # Streamlit's main thread has no running event loop, so asyncio.run() is safe
        return asyncio.run(
            run_graph(
                user_message=user_message,
                user_id=user_id,
                session_id=session_id,
                user_profile=user_profile,
                messages=messages,
            )
        )
    except Exception as e:
        logger.error(f"[Chat] Graph execution error: {str(e)}")
        return {
            "error": str(e),
            "reply": {"message": "Sorry, I encountered an error. Please try again.", "error": True},
        }


def extract_reply_text(final_state: Dict) -> str:
    """
    Extract readable reply text from the graph's final state.

    Handles multiple reply formats:
    - Object with .message attribute
    - Plain dict with "message" key
    - Plain string

    Args:
        final_state: Final state dict from run_graph()

    Returns:
        Reply text string
    """
    reply = final_state.get("reply")

    if reply is None:
        return "Sorry, I could not generate a response."

    # Handle object with .message attribute (e.g., Pydantic model)
    if hasattr(reply, "message"):
        return str(reply.message)

    # Handle dict with "message" key
    if isinstance(reply, dict):
        return reply.get("message", str(reply))

    # Fallback: convert to string
    return str(reply)


def stream_reply(text: str, placeholder, delay: float = 0.018):
    """
    Simulate streaming by writing reply text word-by-word.

    Renders into the given st.empty() placeholder with a cursor indicator `▌`.
    This creates the visual effect of typing without requiring real token streaming.

    Args:
        text: Complete reply text to stream
        placeholder: Streamlit empty placeholder object
        delay: Seconds between word renders (default ~55 wpm read pace)
    """
    words = text.split()

    rendered = ""
    for word in words:
        rendered += word + " "
        # Show cursor while streaming
        placeholder.markdown(rendered + "▌")
        time.sleep(delay)

    # Final render without cursor
    placeholder.markdown(rendered.strip())
    logger.info(f"[Chat] Streamed reply ({len(words)} words)")
