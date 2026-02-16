"""
Unit tests for the resilient HTTP client.

Tests ResilientClient functionality with mocked HTTP responses.
"""

import pytest

from app.context import RequestContext, set_request_context
from app.utils.http_client import ResilientClient


class TestResilientClient:
    """Tests for ResilientClient class."""

    def test_client_initialization(self) -> None:
        """Test client initializes with correct parameters."""
        client = ResilientClient(
            base_url="https://api.example.com",
            timeout=15.0,
            circuit_name="test_circuit",
        )
        assert client.base_url == "https://api.example.com"
        assert client.timeout == 15.0
        assert client.circuit_name == "test_circuit"

    def test_get_headers_includes_context(self) -> None:
        """Test that headers include request context."""
        # Set up a known context
        ctx = RequestContext(
            trace_id="test-trace-123",
            run_id="test-run-456",
            tenant_id="tenant-abc",
            region="eu-west-1",
        )
        set_request_context(ctx)

        client = ResilientClient()
        headers = client._get_headers()

        assert headers["X-Trace-ID"] == "test-trace-123"
        assert headers["X-Run-ID"] == "test-run-456"
        assert headers["X-Tenant-ID"] == "tenant-abc"
        assert headers["X-Region"] == "eu-west-1"

    def test_get_headers_without_run_id(self) -> None:
        """Test headers when run_id is not set."""
        ctx = RequestContext(
            trace_id="test-trace",
            run_id=None,
            tenant_id="tenant",
            region="us-east-1",
        )
        set_request_context(ctx)

        client = ResilientClient()
        headers = client._get_headers()

        assert "X-Trace-ID" in headers
        assert "X-Run-ID" not in headers

    def test_retryable_status_codes(self) -> None:
        """Test that retryable status codes are defined."""
        assert 502 in ResilientClient.RETRYABLE_STATUS_CODES
        assert 503 in ResilientClient.RETRYABLE_STATUS_CODES
        assert 504 in ResilientClient.RETRYABLE_STATUS_CODES
        assert 500 not in ResilientClient.RETRYABLE_STATUS_CODES

    @pytest.mark.asyncio
    async def test_client_not_initialized_error_get(self) -> None:
        """Test that get raises error if client not initialized."""
        client = ResilientClient()

        with pytest.raises(RuntimeError, match="Client not initialized"):
            await client.get("/test")

    @pytest.mark.asyncio
    async def test_client_not_initialized_error_post(self) -> None:
        """Test that post raises error if client not initialized."""
        client = ResilientClient()

        with pytest.raises(RuntimeError, match="Client not initialized"):
            await client.post("/test", json={"key": "value"})


class TestResilientClientContextManager:
    """Tests for ResilientClient async context manager."""

    @pytest.mark.asyncio
    async def test_context_manager_initializes_client(self) -> None:
        """Test async context manager properly initializes client."""
        async with ResilientClient() as client:
            assert client._client is not None

    @pytest.mark.asyncio
    async def test_context_manager_closes_client(self) -> None:
        """Test async context manager properly closes client."""
        client = ResilientClient()
        async with client:
            pass
        assert client._client is None
