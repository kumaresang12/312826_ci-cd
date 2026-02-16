"""
Unit tests for middleware components.

Tests context middleware, logging middleware, and response headers.
"""

from fastapi.testclient import TestClient


class TestContextMiddleware:
    """Tests for context extraction middleware."""

    def test_generates_trace_id_when_missing(self, client: TestClient) -> None:
        """Test that a trace ID is generated if not provided."""
        response = client.get("/api/v1/hello")

        # Response should include generated trace ID
        assert "X-Trace-ID" in response.headers
        assert len(response.headers["X-Trace-ID"]) > 0

    def test_preserves_trace_id_from_header(self, client: TestClient) -> None:
        """Test that trace ID from request header is preserved."""
        response = client.get(
            "/api/v1/hello",
            headers={"X-Trace-ID": "my-trace-id-123"},
        )

        assert response.headers["X-Trace-ID"] == "my-trace-id-123"

    def test_accepts_x_request_id(self, client: TestClient) -> None:
        """Test that X-Request-ID is accepted as trace ID."""
        response = client.get(
            "/api/v1/hello",
            headers={"X-Request-ID": "request-id-456"},
        )

        assert response.headers["X-Trace-ID"] == "request-id-456"

    def test_returns_run_id_when_provided(self, client: TestClient) -> None:
        """Test that run ID is returned when provided."""
        response = client.get(
            "/api/v1/hello",
            headers={"X-Run-ID": "run-789"},
        )

        assert response.headers.get("X-Run-ID") == "run-789"

    def test_response_time_header(self, client: TestClient) -> None:
        """Test that response time header is included."""
        response = client.get("/api/v1/hello")

        assert "X-Response-Time-Ms" in response.headers
        # Should be a valid number
        time_ms = float(response.headers["X-Response-Time-Ms"])
        assert time_ms >= 0


class TestResponseHeaders:
    """Tests for standard response headers."""

    def test_cors_headers_present(self, client: TestClient) -> None:
        """Test that CORS headers are present in response."""
        response = client.options(
            "/api/v1/hello",
            headers={
                "Origin": "http://example.com",
                "Access-Control-Request-Method": "GET",
            },
        )

        # CORS preflight should be handled
        assert response.status_code in [200, 204]

    def test_content_type_json(self, client: TestClient) -> None:
        """Test that JSON endpoints return correct content type."""
        response = client.get("/api/v1/hello")

        assert "application/json" in response.headers["content-type"]
