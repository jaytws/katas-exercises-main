"""Main Streamlit app for the Travel Assistant."""

import sys
import os
import logging
from dotenv import load_dotenv

# Load environment variables from .env file (must be before other imports)
load_dotenv()

# Add capstone directory to path so imports work when running via streamlit
# __file__ = /capstone/travel_assistant/ui/app.py
# We need /capstone in sys.path
capstone_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
if capstone_dir not in sys.path:
    sys.path.insert(0, capstone_dir)

import streamlit as st

from travel_assistant.db import init_db
from travel_assistant.ui.auth import authenticate_user, create_user, get_user_by_id, update_preferences
from travel_assistant.ui.session_manager import new_session_id, load_session_messages, list_user_sessions
from travel_assistant.ui.preferences import render_preferences_form
from travel_assistant.ui.chat import run_graph_sync, extract_reply_text, stream_reply

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init_session_state():
    """Initialize session state keys on first run."""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "user" not in st.session_state:
        st.session_state.user = None
    if "session_id" not in st.session_state:
        st.session_state.session_id = new_session_id()
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "graph_messages" not in st.session_state:
        st.session_state.graph_messages = []
    if "sessions_list" not in st.session_state:
        st.session_state.sessions_list = []
    if "auth_mode" not in st.session_state:
        st.session_state.auth_mode = "signin"
    if "show_preferences" not in st.session_state:
        st.session_state.show_preferences = False


def render_signin_form():
    """Render the sign-in form."""
    st.subheader("Sign In")

    username = st.text_input("Username", key="signin_username")
    password = st.text_input("Password", type="password", key="signin_password")

    if st.button("Sign In", key="signin_button"):
        if not username or not password:
            st.error("Please enter both username and password")
            return

        success, user_dict = authenticate_user(username, password)
        if success and user_dict:
            st.session_state.authenticated = True
            st.session_state.user = user_dict
            st.session_state.session_id = new_session_id()
            st.session_state.messages = []
            st.session_state.graph_messages = []
            st.session_state.sessions_list = list_user_sessions(user_dict["id"])
            st.success("Signed in successfully!")
            st.rerun()
        else:
            st.error("Invalid username or password")


def render_signup_form():
    """Render the sign-up form."""
    st.subheader("Create Account")

    username = st.text_input("Username", key="signup_username")
    email = st.text_input("Email", key="signup_email")
    password = st.text_input("Password", type="password", key="signup_password")
    confirm_password = st.text_input("Confirm Password", type="password", key="signup_confirm")

    st.markdown("### Travel Preferences")
    preferences = render_preferences_form(current={}, key_prefix="signup")

    if st.button("Sign Up", key="signup_button"):
        # Validate inputs
        if not username or not email or not password or not confirm_password:
            st.error("Please fill in all fields")
            return

        if password != confirm_password:
            st.error("Passwords do not match")
            return

        if len(password) < 6:
            st.error("Password must be at least 6 characters")
            return

        # Create user
        success, result = create_user(username, email, password, preferences)
        if success:
            # Auto sign in
            user_dict = get_user_by_id(result)
            if user_dict:
                st.session_state.authenticated = True
                st.session_state.user = user_dict
                st.session_state.session_id = new_session_id()
                st.session_state.messages = []
                st.session_state.graph_messages = []
                st.session_state.sessions_list = list_user_sessions(user_dict["id"])
                st.success("Account created and signed in!")
                st.rerun()
        else:
            st.error(f"Sign up failed: {result}")


def render_auth_page():
    """Render authentication page with signin/signup tabs."""
    st.set_page_config(page_title="Travel Assistant - Sign In", layout="centered")
    st.title("Travel Assistant")
    st.write("Your AI-powered travel planning companion")

    tab1, tab2 = st.tabs(["Sign In", "Sign Up"])

    with tab1:
        render_signin_form()

    with tab2:
        render_signup_form()


def load_and_switch_session(session_id: str):
    """Load a prior session and switch to it."""
    st.session_state.session_id = session_id
    messages = load_session_messages(session_id, st.session_state.user["id"])
    st.session_state.messages = messages
    # Reset graph_messages so hydrate will auto-load from DB
    st.session_state.graph_messages = []
    st.rerun()


def render_sidebar():
    """Render the left sidebar with session management and preferences."""
    with st.sidebar:
        st.title(f"Welcome, {st.session_state.user['username']}!")

        # New chat button
        if st.button("➕ New Chat", key="new_chat_btn"):
            st.session_state.session_id = new_session_id()
            st.session_state.messages = []
            st.session_state.graph_messages = []
            st.rerun()

        st.divider()

        # Edit preferences
        with st.expander("⚙️ Edit Preferences", expanded=st.session_state.show_preferences):
            updated_prefs = render_preferences_form(
                current=st.session_state.user["preferences"],
                key_prefix="sidebar",
            )
            if st.button("Save Preferences", key="save_prefs_btn"):
                success = update_preferences(st.session_state.user["id"], updated_prefs)
                if success:
                    st.session_state.user["preferences"] = updated_prefs
                    st.success("Preferences saved!")
                else:
                    st.error("Failed to save preferences")

        st.divider()

        # Recent sessions
        st.markdown("### 📋 Recent Sessions")
        sessions = list_user_sessions(st.session_state.user["id"])
        st.session_state.sessions_list = sessions

        if sessions:
            for session in sessions:
                label = session["label"]
                # Highlight current session
                if session["session_id"] == st.session_state.session_id:
                    label = f"→ **{label}**"

                if st.button(label, key=f"sess_{session['session_id']}", use_container_width=True):
                    load_and_switch_session(session["session_id"])
        else:
            st.info("No prior sessions yet. Start a new chat!")

        st.divider()

        # Sign out
        if st.button("🚪 Sign Out", key="signout_btn"):
            st.session_state.authenticated = False
            st.session_state.user = None
            st.session_state.session_id = new_session_id()
            st.session_state.messages = []
            st.session_state.graph_messages = []
            st.rerun()


def handle_user_message(prompt: str):
    """
    Process a user message through the graph.

    Graph handles all validation (input guardrails, output redaction).

    Args:
        prompt: User's input text
    """
    # Append user message to display
    st.session_state.messages.append({"role": "user", "content": prompt})

    # Create placeholder for assistant response
    with st.chat_message("assistant"):
        response_placeholder = st.empty()

        # Show loading spinner while graph runs
        with st.spinner("🤔 Thinking..."):
            # Call graph (handles input validation internally)
            final_state = run_graph_sync(
                user_message=prompt,
                user_id=st.session_state.user["id"],
                session_id=st.session_state.session_id,
                user_profile=st.session_state.user["preferences"],
                messages=st.session_state.graph_messages,
            )

        # Check if graph returned an error (validation failed)
        if final_state.get("error"):
            error_message = final_state.get("error", "An error occurred")
            st.error(f"⚠️ {error_message}")
            # Remove the user message we just added since it was invalid
            st.session_state.messages.pop()
            return

        # Extract reply text (may be redacted by graph)
        reply_text = extract_reply_text(final_state)

        # Stream reply word-by-word
        stream_reply(reply_text, response_placeholder)

        # Append assistant message to history
        st.session_state.messages.append({"role": "assistant", "content": reply_text})

        # Update graph messages from final state (for next turn)
        st.session_state.graph_messages = final_state.get("messages", [])

        # Refresh sessions list (new turn added to DB)
        st.session_state.sessions_list = list_user_sessions(st.session_state.user["id"])


def render_chat_page():
    """Render the main chat interface."""
    st.set_page_config(page_title="Travel Assistant", layout="wide")

    # Render sidebar
    render_sidebar()

    # Main chat area
    st.title("✈️ Travel Assistant")
    st.write("Ask me anything about travel in India!")

    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Chat input
    if prompt := st.chat_input("Ask me about travel destinations..."):
        handle_user_message(prompt)


def main():
    """Main app entry point."""
    # Initialize database
    init_db()

    # Initialize session state
    init_session_state()

    # Render appropriate page
    if not st.session_state.authenticated:
        render_auth_page()
    else:
        render_chat_page()


if __name__ == "__main__":
    main()
