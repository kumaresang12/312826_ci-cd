"""
Pytest configuration and fixtures.

This module provides shared fixtures for testing the FastAPI application.
"""

import asyncio
from collections.abc import AsyncGenerator, Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from app.config import Settings, get_settings
from app.main import create_app


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_settings() -> Settings:
    """
    Create test settings with sensible defaults.

    Override specific settings in individual tests as needed.
    """
    return Settings(
        service_name="test-service",
        service_version="1.0.0-test",
        environment="local",  # Must be one of: local, dev, staging, prod
        debug=True,
        log_level="DEBUG",
        opa_enabled=False,
        enable_tracing=False,
        enable_metrics=True,
    )


@pytest.fixture
def app(test_settings: Settings) -> Any:
    """
    Create FastAPI app instance for testing.

    Uses test settings to disable OPA and tracing.
    """
    # Clear settings cache and override
    get_settings.cache_clear()

    # Monkey-patch get_settings to return test settings
    import app.config
    original_get_settings = app.config.get_settings
    app.config.get_settings = lambda: test_settings

    # Import main module fresh to pick up new settings
    application = create_app()

    yield application

    # Restore original
    app.config.get_settings = original_get_settings
    get_settings.cache_clear()


@pytest.fixture
def client(app: Any) -> Generator[TestClient, None, None]:
    """
    Create synchronous test client.

    Use this for simple tests that don't require async operations.
    """
    with TestClient(app) as c:
        yield c


@pytest.fixture
async def async_client(app: Any) -> AsyncGenerator[AsyncClient, None]:
    """
    Create async test client.

    Use this for tests that need to test async behavior.
    """
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


@pytest.fixture
def mock_headers() -> dict[str, str]:
    """Standard headers for testing context propagation."""
    return {
        "X-Trace-ID": "test-trace-id-12345",
        "X-Run-ID": "test-run-id-67890",
        "X-Tenant-ID": "test-tenant",
        "X-Region": "test-region",
    }
