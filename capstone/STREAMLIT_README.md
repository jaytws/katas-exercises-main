# Streamlit Travel Assistant UI

A full-featured web UI for the Travel Assistant built with Streamlit.

## Features

✅ **User Authentication** — Sign up and sign in with username/password
✅ **Travel Preferences** — Set preferences during signup, edit anytime
✅ **Chat History** — View and load previous conversations from sidebar
✅ **Session Management** — Create new chats, switch between past sessions
✅ **Streaming Replies** — Watch responses appear word-by-word (simulated streaming)
✅ **Persistent Storage** — All messages and preferences saved to database

## Installation

### 1. Install Dependencies

Add Streamlit to your environment:

```bash
cd /Users/jaythangavel/AIFSD/katas-exercises-main/capstone

# Using uv (recommended)
uv add streamlit

# Or using pip
pip install streamlit
```

### 2. Verify Database Setup

The app automatically initializes the database tables on startup, including:
- `users` — User accounts and preferences
- `conversation_history` — Chat messages (already existed)
- `rag_documents`, `rag_chunks`, etc. — RAG documents (already existed)

## Running the App

### Start the Streamlit Server

```bash
cd /Users/jaythangavel/AIFSD/katas-exercises-main/capstone

streamlit run travel_assistant/ui/app.py
```

The app will open in your browser at `http://localhost:8501`

### First Time Setup

1. **Sign Up** — Create a new account with:
   - Username (unique)
   - Email
   - Password
   - Travel preferences (style, budget, regions, interests)

2. **Sign In** — Use your credentials to log in

3. **Chat** — Start asking about travel destinations!

## App Structure

### Pages

- **Sign In / Sign Up** — Authentication page
- **Chat** — Main conversation interface with sidebar

### Left Sidebar

- **New Chat** button — Create a new conversation session
- **Edit Preferences** — Update your travel preferences
- **Recent Sessions** — Click to load previous conversations
- **Sign Out** — Log out of your account

### Chat Interface

- **Message Display** — Shows conversation history
- **Input Box** — Type your travel questions
- **Streaming** — Responses appear word-by-word with visual typing effect

## Architecture

### Files Created

| File | Purpose |
|------|---------|
| `ui/app.py` | Main Streamlit app entry point |
| `ui/auth.py` | User signup, signin, password hashing |
| `ui/session_manager.py` | Session creation and loading |
| `ui/preferences.py` | Reusable preferences form widget |
| `ui/chat.py` | Graph execution, reply extraction, streaming |

### Files Modified

| File | Change |
|------|--------|
| `travel_assistant/rag/models.py` | Added `User` SQLAlchemy model |
| `travel_assistant/conversation.py` | Added `get_user_sessions()` helper |
| `travel_assistant/pyproject.toml` | Added streamlit dependency |

## How It Works

### Authentication

- Passwords are hashed using `SHA-256(password + username)` (no external dependencies)
- Each user has a unique account in the `users` table
- Session tokens are managed via Streamlit's `session_state`

### Chat Sessions

- Each conversation gets a unique UUID session ID
- Messages are stored in `conversation_history` table
- User can load prior sessions from sidebar

### Preferences

- Travel preferences stored as JSON in user record
- Can be edited anytime in the sidebar
- Passed to the graph as `user_profile` for personalized responses

### Streaming

- Graph returns the full reply at once (via `ainvoke()`)
- Reply text is split word-by-word and rendered with `st.empty()` placeholder
- Visual cursor `▌` appears while typing, disappears at the end
- Creates UX equivalent to real token streaming without graph changes

## Troubleshooting

### "ModuleNotFoundError: No module named 'streamlit'"

Install Streamlit:
```bash
uv add streamlit
# or
pip install streamlit
```

### "No such table: users"

Database tables are created automatically on first app run. If this doesn't work:

```bash
python -c "from travel_assistant.db import init_db; init_db()"
```

### "Sign up fails with 'Username or email already exists'"

That username/email is already taken. Try a different one.

### Chat is slow / times out

The graph execution can take 10-30 seconds for complex multi-agent queries. This is normal.
- **Tip:** Keep queries focused (e.g., "Best beaches in Goa" vs. "Tell me everything about India")

### Preferences aren't saving

Check that:
1. You clicked the "Save Preferences" button
2. Your database is writable (check `travel_assistant.db` file permissions)

## Customization

### Add More Preferences

Edit `ui/preferences.py`:

```python
TRAVEL_STYLES = ["adventure", "relaxation", ...]  # Add your options
REGION_OPTIONS = ["Goa", "Kerala", ...]           # Add more regions
INTEREST_OPTIONS = ["beaches", "trekking", ...]   # Add more interests
```

### Change Streaming Speed

Edit `ui/chat.py` in the `stream_reply()` function:

```python
stream_reply(reply_text, placeholder, delay=0.018)  # Change delay (seconds per word)
```

- `delay=0.01` — Fast (100 words/sec)
- `delay=0.018` — Normal (~55 wpm)
- `delay=0.05` — Slow (20 wpm)

### Enable Real Token Streaming (Advanced)

Currently uses simulated word-by-word streaming. For real token-level streaming from the LLM:

1. Modify `ui/chat.py` to use `compiled_graph.astream_events()`
2. Extract token events from the narrator agent
3. Stream tokens directly to Streamlit

This requires changes to `graph/nodes.py` to integrate pydantic-ai's streaming API.

## Production Deployment

For production use:

1. Use a real database (PostgreSQL recommended)
2. Set `DATABASE_URL` environment variable
3. Run Streamlit with proper security:
   ```bash
   streamlit run ui/app.py \
     --logger.level=info \
     --client.showErrorDetails=false \
     --server.port=8000
   ```
4. Use a reverse proxy (nginx) with HTTPS
5. Set strong passwords for users

## Next Steps

- 🎨 Customize UI colors/themes with Streamlit config
- 📊 Add analytics dashboard (user activity, popular destinations)
- 🔄 Add ability to export conversations as PDF
- 🌐 Integrate with a web API layer
- 📱 Create a mobile-friendly version
