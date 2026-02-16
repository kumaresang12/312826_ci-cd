"""
Unit tests for hello world endpoints.

Tests the /api/v1/hello and /api/v1/context endpoints.
"""

from fastapi.testclient import TestClient


class TestHelloEndpoints:
    """Tests for hello world endpoints."""

    def test_hello_get_default_name(self, client: TestClient) -> None:
        """Test GET /api/v1/hello with default name."""
        response = client.get("/api/v1/hello")

        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Hello, World!"
        assert "trace_id" in data
        assert "tenant_id" in data
        assert "region" in data

    def test_hello_get_custom_name(self, client: TestClient) -> None:
        """Test GET /api/v1/hello with custom name."""
        response = client.get("/api/v1/hello?name=FastAPI")

        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Hello, FastAPI!"

    def test_hello_get_with_context_headers(
        self, client: TestClient, mock_headers: dict[str, str]
    ) -> None:
        """Test that context headers are propagated in response."""
        response = client.get("/api/v1/hello", headers=mock_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["trace_id"] == "test-trace-id-12345"
        assert data["tenant_id"] == "test-tenant"
        assert data["region"] == "test-region"

    def test_hello_post_with_body(self, client: TestClient) -> None:
        """Test POST /api/v1/hello with request body."""
        response = client.post(
            "/api/v1/hello",
            json={"name": "Developer", "greeting": "Greetings"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Greetings, Developer!"

    def test_hello_post_default_greeting(self, client: TestClient) -> None:
        """Test POST /api/v1/hello with default greeting."""
        response = client.post(
            "/api/v1/hello",
            json={"name": "User"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Hello, User!"

    def test_hello_post_validation_error(self, client: TestClient) -> None:
        """Test POST /api/v1/hello with invalid body."""
        response = client.post(
            "/api/v1/hello",
            json={},  # Missing required 'name' field
        )

        assert response.status_code == 422  # Validation error

    def test_hello_post_name_too_long(self, client: TestClient) -> None:
        """Test POST /api/v1/hello with name exceeding max length."""
        response = client.post(
            "/api/v1/hello",
            json={"name": "x" * 101},  # Exceeds max_length=100
        )

        assert response.status_code == 422


class TestContextEndpoint:
    """Tests for context debug endpoint."""

    def test_context_returns_request_info(self, client: TestClient) -> None:
        """Test GET /api/v1/context returns context information."""
        response = client.get("/api/v1/context")

        assert response.status_code == 200
        data = response.json()
        assert "trace_id" in data
        assert "tenant_id" in data
        assert "region" in data
        assert data["path"] == "/api/v1/context"
        assert data["method"] == "GET"

    def test_context_propagates_headers(
        self, client: TestClient, mock_headers: dict[str, str]
    ) -> None:
        """Test that headers are correctly propagated to context."""
        response = client.get("/api/v1/context", headers=mock_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["trace_id"] == "test-trace-id-12345"
        assert data["run_id"] == "test-run-id-67890"
        assert data["tenant_id"] == "test-tenant"
        assert data["region"] == "test-region"
