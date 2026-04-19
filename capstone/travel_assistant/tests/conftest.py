"""Pytest configuration for travel assistant tests.

Configures:
- pytest-asyncio for async test support
- Database fixtures
- Test markers
"""

import pytest
import asyncio

# Configure pytest-asyncio
pytest_plugins = ("pytest_asyncio",)


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers", "asyncio: mark test as async (requires pytest-asyncio)"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow (integration tests)"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
