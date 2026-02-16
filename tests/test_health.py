"""
Unit tests for health check endpoints.

Tests the /healthz, /readyz, and /metrics endpoints.
"""

from fastapi.testclient import TestClient


class TestHealthEndpoints:
    """Tests for health check endpoints."""

    def test_healthz_returns_200(self, client: TestClient) -> None:
        """Test that /healthz returns 200 OK."""
        response = client.get("/healthz")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "service" in data
        assert "version" in data
        assert "environment" in data

    def test_healthz_returns_service_info(self, client: TestClient) -> None:
        """Test that /healthz returns correct service information."""
        response = client.get("/healthz")

        data = response.json()
        # Check that service info fields are present and non-empty
        assert "service" in data and len(data["service"]) > 0
        assert "version" in data and len(data["version"]) > 0
        assert "environment" in data and data["environment"] in ["local", "dev", "staging", "prod"]

    def test_readyz_returns_200_when_ready(self, client: TestClient) -> None:
        """Test that /readyz returns 200 when all checks pass."""
        response = client.get("/readyz")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"
        assert "checks" in data
        assert data["checks"]["application"] is True

    def test_readyz_returns_service_info(self, client: TestClient) -> None:
        """Test that /readyz returns service information."""
        response = client.get("/readyz")

        data = response.json()
        # Check that service info fields are present and non-empty
        assert "service" in data and len(data["service"]) > 0
        assert "version" in data and len(data["version"]) > 0

    def test_metrics_returns_prometheus_format(self, client: TestClient) -> None:
        """Test that /metrics returns Prometheus format."""
        response = client.get("/metrics")

        assert response.status_code == 200
        # Prometheus content type
        assert "text/plain" in response.headers["content-type"] or \
               "text/plain" in str(response.headers.get("content-type", ""))
        # Should contain some metric data
        content = response.text
        assert len(content) > 0
