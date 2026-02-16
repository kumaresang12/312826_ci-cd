"""
Unit tests for request context management.

Tests context variable propagation and the RequestContext dataclass.
"""

from app.context import (
    RequestContext,
    get_request_context,
    reset_request_context,
    set_request_context,
)


class TestRequestContext:
    """Tests for RequestContext dataclass."""

    def test_context_default_values(self) -> None:
        """Test that RequestContext has sensible defaults."""
        ctx = RequestContext()

        assert ctx.trace_id is not None
        assert len(ctx.trace_id) > 0
        assert ctx.run_id is None
        assert ctx.tenant_id == "default"
        assert ctx.region == "us-east-1"
        assert ctx.extra == {}

    def test_context_custom_values(self) -> None:
        """Test RequestContext with custom values."""
        ctx = RequestContext(
            trace_id="custom-trace",
            run_id="run-123",
            tenant_id="acme-corp",
            region="eu-west-1",
            extra={"custom": "data"},
        )

        assert ctx.trace_id == "custom-trace"
        assert ctx.run_id == "run-123"
        assert ctx.tenant_id == "acme-corp"
        assert ctx.region == "eu-west-1"
        assert ctx.extra == {"custom": "data"}

    def test_context_to_dict(self) -> None:
        """Test RequestContext.to_dict() method."""
        ctx = RequestContext(
            trace_id="trace-123",
            run_id="run-456",
            tenant_id="tenant-789",
            region="ap-south-1",
            extra={"key": "value"},
        )

        result = ctx.to_dict()

        assert result["trace_id"] == "trace-123"
        assert result["run_id"] == "run-456"
        assert result["tenant_id"] == "tenant-789"
        assert result["region"] == "ap-south-1"
        assert result["key"] == "value"  # Extra is flattened

    def test_context_to_dict_without_run_id(self) -> None:
        """Test to_dict when run_id is None."""
        ctx = RequestContext(trace_id="trace-123")
        result = ctx.to_dict()

        assert result["run_id"] is None


class TestContextVariables:
    """Tests for context variable functions."""

    def test_set_and_get_context(self) -> None:
        """Test setting and getting request context."""
        ctx = RequestContext(
            trace_id="test-trace",
            tenant_id="test-tenant",
        )

        set_request_context(ctx)
        retrieved = get_request_context()

        assert retrieved.trace_id == "test-trace"
        assert retrieved.tenant_id == "test-tenant"

    def test_reset_context(self) -> None:
        """Test resetting context to defaults."""
        # Set custom context
        ctx = RequestContext(
            trace_id="custom-trace",
            tenant_id="custom-tenant",
        )
        set_request_context(ctx)

        # Reset
        reset_request_context()

        # Should be new default context
        retrieved = get_request_context()
        assert retrieved.trace_id != "custom-trace"
        assert retrieved.tenant_id == "default"
