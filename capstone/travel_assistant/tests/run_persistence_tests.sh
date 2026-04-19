#!/bin/bash

# Run conversation persistence tests

set -e

echo "=========================================="
echo "Travel Assistant Persistence Tests"
echo "=========================================="
echo ""

# Check if pytest is installed
if ! command -v pytest &> /dev/null; then
    echo "ERROR: pytest not found. Install with:"
    echo "  pip install -r capstone/travel_assistant/tests/requirements-test.txt"
    exit 1
fi

# Check if pytest-asyncio is installed
python -c "import pytest_asyncio" 2>/dev/null || {
    echo "ERROR: pytest-asyncio not found. Install with:"
    echo "  pip install pytest-asyncio"
    exit 1
}

# Change to project root
cd "$(dirname "$0")/../../.."

echo "[1/4] Running Database Model Tests..."
echo "----------------------------------------------"
pytest capstone/travel_assistant/tests/test_conversation_persistence.py::TestConversationHistoryModel -v --tb=short
echo ""

echo "[2/4] Running Utility Function Tests..."
echo "----------------------------------------------"
pytest capstone/travel_assistant/tests/test_conversation_persistence.py::TestConversationUtilityFunctions -v --tb=short
echo ""

echo "[3/4] Running Integration Tests..."
echo "----------------------------------------------"
pytest capstone/travel_assistant/tests/test_conversation_persistence.py::TestIntegrationPersistence -v --tb=short -s
echo ""

echo "[4/4] Running All Tests Together..."
echo "----------------------------------------------"
pytest capstone/travel_assistant/tests/test_conversation_persistence.py -v --tb=short
echo ""

echo "=========================================="
echo "✅ All Persistence Tests Complete!"
echo "=========================================="
echo ""
echo "Summary:"
echo "- Database model working ✓"
echo "- Utility functions working ✓"
echo "- Graph persistence working ✓"
echo "- Multi-turn conversations working ✓"
echo "- Auto-load in hydrate working ✓"
echo ""
echo "Next steps:"
echo "1. Build API server (/chat endpoint)"
echo "2. Create UI conversation display"
echo "3. Run load tests"
echo "4. Deploy to production"
