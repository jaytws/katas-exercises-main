# Testing Guide - Conversation Persistence

Complete guide to running and understanding the conversation persistence tests.

## Quick Start

### 1. Install Dependencies
```bash
pip install -r capstone/travel_assistant/tests/requirements-test.txt
```

### 2. Run All Tests
```bash
cd /Users/jaythangavel/AIFSD/katas-exercises-main
pytest capstone/travel_assistant/tests/test_conversation_persistence.py -v
```

### 3. Run with Script (Recommended)
```bash
./capstone/travel_assistant/tests/run_persistence_tests.sh
```

**Expected Output:** All 14 tests pass in ~45 seconds

---

## Test Structure

### Unit Tests (Fast ~10s)

#### 1. TestConversationHistoryModel
Tests the SQLAlchemy database model for saving/retrieving messages.

```
✓ test_save_conversation_turn
✓ test_retrieve_conversation_turn
✓ test_metadata_preservation
```

**What it validates:**
- Messages save to database correctly
- Records can be retrieved by ID
- JSON metadata preserved exactly

**Run only these:**
```bash
pytest capstone/travel_assistant/tests/test_conversation_persistence.py::TestConversationHistoryModel -v
```

#### 2. TestConversationUtilityFunctions
Tests the conversation.py helper functions.

```
✓ test_get_conversation_history_empty
✓ test_get_conversation_history_single_turn
✓ test_get_conversation_history_multiple_turns
✓ test_get_recent_messages_for_graph_empty
✓ test_get_recent_messages_for_graph_format
✓ test_get_recent_messages_limit
✓ test_clear_conversation_history
```

**What it validates:**
- Conversations load for UI (oldest first)
- Messages format correctly for graph state
- Limit parameter works
- Clear operation removes data

**Run only these:**
```bash
pytest capstone/travel_assistant/tests/test_conversation_persistence.py::TestConversationUtilityFunctions -v
```

---

### Integration Tests (Slow ~30s)

#### 3. TestIntegrationPersistence
Tests the full graph execution with real message persistence.

```
✓ test_single_turn_persistence
✓ test_multi_turn_persistence
✓ test_auto_load_in_hydrate
✓ test_metadata_captured
```

**What it validates:**
- Messages save after graph completes
- Multiple turns accumulate in database
- Hydrate node auto-loads messages when not provided
- Metadata captured (routing, agents, RAG usage)

**Run only these:**
```bash
pytest capstone/travel_assistant/tests/test_conversation_persistence.py::TestIntegrationPersistence -v -s
```

---

## What Each Test Does

### test_save_conversation_turn
```
Save a message to database
├─ Create ConversationHistory record
├─ Commit to database
└─ Verify ID and timestamp assigned
```

### test_retrieve_conversation_turn
```
Retrieve saved message
├─ Save message to database
├─ Query by record ID
└─ Verify all fields match
```

### test_get_conversation_history_multiple_turns
```
Load conversation for UI
├─ Save 3 conversation turns
├─ Call get_conversation_history()
└─ Verify returned in order (oldest first)
```

### test_single_turn_persistence (Integration)
```
Graph execution saves message
├─ Execute: run_graph("Where should I go?", messages=[])
├─ Graph processes and generates reply
├─ node_save_and_end saves to database
├─ Retrieve from database
└─ Verify saved correctly
```

### test_multi_turn_persistence (Integration)
```
Multi-turn conversation
├─ Turn 1: run_graph("Where should I go?")
│  └─ Saves to database
├─ Turn 2: run_graph("Tell me more", messages=turn1_data)
│  └─ Saves to database
└─ Verify both turns in database in order
```

### test_auto_load_in_hydrate (Integration)
```
Auto-loading messages
├─ Turn 1: run_graph(..., messages=[])
│  └─ Saves message
├─ Turn 2: run_graph(..., messages=[])  ← Empty!
│  ├─ node_hydrate detects empty messages
│  ├─ Auto-loads from database using session_id
│  └─ Saves new message
└─ Verify both turns persisted
```

---

## Running Different Test Suites

### Run All (Everything)
```bash
pytest capstone/travel_assistant/tests/test_conversation_persistence.py -v
```
**Time:** ~45s
**Tests:** 14 (3+7+4)

### Run Fast Only (Unit Tests)
```bash
pytest capstone/travel_assistant/tests/test_conversation_persistence.py -v -m "not integration"
```
**Time:** ~10s
**Tests:** 10 (3+7)

### Run Integration Only
```bash
pytest capstone/travel_assistant/tests/test_conversation_persistence.py -v -m "integration"
```
**Time:** ~30s
**Tests:** 4

### Run Specific Test
```bash
pytest capstone/travel_assistant/tests/test_conversation_persistence.py::TestIntegrationPersistence::test_multi_turn_persistence -v -s
```
**Time:** ~10s
**Tests:** 1

---

## Understanding Test Output

### Successful Run
```
test_conversation_persistence.py::TestConversationHistoryModel::test_save_conversation_turn PASSED
test_conversation_persistence.py::TestConversationHistoryModel::test_retrieve_conversation_turn PASSED
test_conversation_persistence.py::TestConversationHistoryModel::test_metadata_preservation PASSED
...
========================= 14 passed in 45.32s =========================
```

### Failed Test
```
test_conversation_persistence.py::TestIntegrationPersistence::test_multi_turn_persistence FAILED

assert len(history) == 2
AssertionError: assert 1 == 2
```

**What to check:**
1. Is the database table created? (`init_db()` called?)
2. Are messages actually being saved in `node_save_and_end`?
3. Is `session_id` and `user_id` being passed correctly?

### Slow Test Warning
```
test_conversation_persistence.py::TestIntegrationPersistence::test_auto_load_in_hydrate PASSED [12.45s]
```

Integration tests are slow because they:
- Initialize graph
- Run agents (LLM calls)
- Save to database
- Load from database

This is expected and normal.

---

## Debugging Failed Tests

### Enable Debug Output
```bash
pytest capstone/travel_assistant/tests/test_conversation_persistence.py::TestIntegrationPersistence::test_multi_turn_persistence -v -s
```

The `-s` flag shows print statements and log output.

### Check Database Directly
```python
from capstone.travel_assistant.db import DatabaseManager
from capstone.travel_assistant.rag.models import ConversationHistory

with DatabaseManager() as db:
    records = db.query(ConversationHistory).all()
    for record in records:
        print(f"{record.user_id}: {record.user_message}")
```

### Reset Test Database
```python
from capstone.travel_assistant.conversation import clear_conversation_history

clear_conversation_history("test_session_persistence")
```

---

## Performance Expectations

| Test Type | Count | Time | Notes |
|-----------|-------|------|-------|
| Model tests | 3 | ~2s | Direct DB operations |
| Utility tests | 7 | ~8s | DB queries + formatting |
| Integration | 4 | ~30s | Graph execution + LLM |
| **Total** | **14** | **~45s** | Full suite |

**Unit tests can run frequently** (on save)
**Integration tests run less often** (before deployment)

---

## Test Lifecycle

### Before Each Test
```python
@pytest.fixture(scope="function")
def setup_test_db():
    init_db()  # Create tables
    yield      # Run test
    # Cleanup (automatic)
```

### Test Data
- Session: `test_session_persistence`
- User: `test_user_persistence`
- All data cleaned up after each test

---

## Continuous Integration

### GitHub Actions Example
```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: '3.11'
      - run: pip install -r capstone/travel_assistant/tests/requirements-test.txt
      - run: pytest capstone/travel_assistant/tests/ -v
```

---

## Common Issues & Solutions

### Issue: "Unknown pytest.mark.asyncio"
**Solution:** Install pytest-asyncio
```bash
pip install pytest-asyncio
```

### Issue: "No such table: conversation_history"
**Solution:** Database not initialized
```python
from capstone.travel_assistant.db import init_db
init_db()
```

### Issue: Tests hang/timeout
**Solution:** Graph taking too long
- Check if LLM is responding
- Run with timeout: `pytest --timeout=300`
- Run unit tests instead: `pytest -m "not integration"`

### Issue: "This event loop is already running"
**Solution:** Nested event loops - verify pytest.ini has `asyncio_mode = auto`

---

## Next Steps After Tests Pass

✅ Tests verify persistence works
👉 Build API server (/chat endpoint)
👉 Create UI conversation display
👉 Run load tests with concurrent users
👉 Deploy to production

---

## Additional Resources

- **Test File:** `capstone/travel_assistant/tests/test_conversation_persistence.py`
- **Configuration:** `capstone/travel_assistant/tests/pytest.ini`
- **Fixtures:** `capstone/travel_assistant/tests/conftest.py`
- **Dependencies:** `capstone/travel_assistant/tests/requirements-test.txt`
- **Conversation Code:** `capstone/travel_assistant/conversation.py`
- **Graph Code:** `capstone/travel_assistant/graph/graph.py`
