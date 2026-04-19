# Travel Assistant Agent Evals

Comprehensive Pydantic Evals test suite with:
- **7 Unit Tests** - Individual agent evaluation with mocked dependencies
- **1 Integration Test** - Full LangGraph pipeline with database, RAG, and memory

## Structure

```
evals/
  agents/                               (Unit tests - individual agents)
    conftest.py                         (Reusable stub data)
    evals_router.py                     (Router agent - 3 test cases)
    evals_general_reply.py              (General reply agent - 2 test cases)
    evals_location_suggester.py         (Location suggester - 2 test cases)
    evals_weather_analyzer.py           (Weather analyzer - 2 test cases)
    evals_critic.py                     (Critic agent - 2 test cases)
    evals_location_detail.py            (Location detail - 2 test cases)
    evals_reply_narrator.py             (Reply narrator - 2 test cases)

  evals_integration.py                  (Integration test - full pipeline, 3 test cases)
```

## Unit Tests vs Integration Test

### Unit Tests (agents/evals_*.py)
- **Scope:** Single agent in isolation
- **Dependencies:** Mocked (conftest.py stubs)
- **Database:** No
- **RAG:** No
- **Speed:** Fast (seconds)
- **What it validates:** Agent logic and output format

### Integration Test (evals_integration.py)
- **Scope:** Full LangGraph pipeline
- **Dependencies:** Real agents, database, RAG, memory
- **Database:** Yes (setup + teardown)
- **RAG:** Yes (corpus ingestion)
- **Speed:** Slower (minutes)
- **What it validates:** System behavior end-to-end, session context, agent coordination

## Running Tests

### Run individual unit tests

```bash
# Router agent (3 test cases)
python -m capstone.travel_assistant.evals.agents.evals_router

# General reply agent (2 test cases)
python -m capstone.travel_assistant.evals.agents.evals_general_reply

# Location suggester agent (2 test cases)
python -m capstone.travel_assistant.evals.agents.evals_location_suggester

# Weather analyzer agent (2 test cases)
python -m capstone.travel_assistant.evals.agents.evals_weather_analyzer

# Critic agent (2 test cases)
python -m capstone.travel_assistant.evals.agents.evals_critic

# Location detail agent (2 test cases)
python -m capstone.travel_assistant.evals.agents.evals_location_detail

# Reply narrator agent (2 test cases)
python -m capstone.travel_assistant.evals.agents.evals_reply_narrator
```

### Run integration test

```bash
# Full pipeline test with database, RAG, and memory setup/teardown
python -m capstone.travel_assistant.evals.evals_integration
```

### Run all tests

```bash
# Unit tests
for agent in router general_reply location_suggester weather_analyzer critic location_detail reply_narrator; do
    python -m capstone.travel_assistant.evals.agents.evals_$agent
done

# Integration test
python -m capstone.travel_assistant.evals.evals_integration
```

## Unit Test Design

Each unit test:
- Imports reusable stub data from `conftest.py`
- Calls a single agent function
- Passes mocked location candidates/weather data as needed
- Uses LLMJudge for output evaluation
- Takes 5-30 seconds per test case

Example structure:
```python
from .conftest import mock_location_candidates, mock_weather_analysis_ideal

async def evaluate_weather_analyzer(user_message, candidates, travel_dates):
    result = await analyze_weather(
        location_candidates=candidates,  # Mocked
        user_message=user_message,
        travel_dates=travel_dates,
        context="...",
    )
    return result

dataset = Dataset[str, str, Any](
    name="weather_analyzer_evals",
    cases=[...],
    evaluators=[LLMJudge(...)],
)
```

## Integration Test Flow

```
┌─────────────────────────────────────────┐
│  SETUP PHASE                            │
│  ├─ init_db()                          │
│  ├─ ingest_corpus_async()              │
│  └─ init_memory_tables()               │
└─────────────────────────────────────────┘
                 ↓
┌─────────────────────────────────────────┐
│  TEST PHASE (3 test cases)              │
│  ├─ Test 1: Travel Recommendation      │
│  │    (full pipeline execution)        │
│  ├─ Test 2: Detail Follow-up           │
│  │    (same session, tests context)    │
│  └─ Test 3: Chitchat                   │
│       (short-path routing)             │
└─────────────────────────────────────────┘
                 ↓
┌─────────────────────────────────────────┐
│  EVALUATION PHASE                       │
│  └─ LLMJudge assessment of all tests   │
└─────────────────────────────────────────┘
                 ↓
┌─────────────────────────────────────────┐
│  TEARDOWN PHASE                         │
│  ├─ Delete test sessions               │
│  ├─ Clean memory tables                │
│  ├─ Close DB connections               │
│  └─ Print summary report               │
└─────────────────────────────────────────┘
```

## Unit Test Cases Summary

| Agent | Test Cases | Coverage |
|-------|-----------|----------|
| Router | 3 | Travel query, chitchat, detail request |
| General Reply | 2 | Greeting, capability question |
| Location Suggester | 2 | Beach vacation, adventure trip |
| Weather Analyzer | 2 | Ideal conditions (Oct), challenging (Jan) |
| Critic | 2 | Valid rankings, quality gates |
| Location Detail | 2 | Goa info, Himalayas info |
| Reply Narrator | 2 | Multi-candidate, adventure synthesis |
| **Total** | **15** | Complete agent coverage |

## Integration Test Cases Summary

| Test | Scenario | Validates |
|------|----------|-----------|
| 1 | Travel Recommendation | Full pipeline, router → suggester → weather → critic → narrator |
| 2 | Detail Follow-up | Session memory, context carryover, detail request routing |
| 3 | Chitchat | Short-path routing, general reply agent, non-travel intent |
| **Total** | **3** | End-to-end system behavior |

## LLMJudge Evaluation

All tests use Claude Haiku as judge with rubrics tailored to:
- Agent-specific criteria (unit tests)
- System behavior criteria (integration test)

Results include:
- Pass/fail status
- LLM judge reasoning
- Execution time
- Detailed output comparison

## Status

- ✅ Unit Tests: 15 test cases across 7 agents (ready to run)
- ✅ Integration Test: 3 test cases (ready to run)
- ✅ Setup/Teardown: Database and RAG handling (implemented)
- ⏳ CI/CD Integration: Ready for pipeline

## Next Steps

1. Run unit tests to validate individual agents
2. Run integration test to validate system behavior
3. Review LLM judge reasoning in reports
4. Fix any failing tests
5. Integrate into CI/CD pipeline (GitHub Actions, etc.)
