"""
Unit tests for OPA middleware.

Tests the OPA middleware policy enforcement functionality.
"""

from unittest.mock import MagicMock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.context import RequestContext
from app.middleware.opa import OPAMiddleware


class TestOPAMiddleware:
    """Tests for OPAMiddleware class."""

    def test_skip_paths_default(self) -> None:
        """Test that default skip paths are set."""
        app = FastAPI()
        middleware = OPAMiddleware(app)

        assert "/healthz" in middleware.SKIP_PATHS
        assert "/readyz" in middleware.SKIP_PATHS
        assert "/metrics" in middleware.SKIP_PATHS
        assert "/docs" in middleware.SKIP_PATHS

    def test_skip_paths_custom(self) -> None:
        """Test adding custom skip paths."""
        app = FastAPI()
        middleware = OPAMiddleware(app, skip_paths={"/custom", "/another"})

        assert "/custom" in middleware.SKIP_PATHS
        assert "/another" in middleware.SKIP_PATHS
        # Default paths still present
        assert "/healthz" in middleware.SKIP_PATHS

    def test_fail_open_default(self) -> None:
        """Test that fail_open is False by default."""
        app = FastAPI()
        middleware = OPAMiddleware(app)

        assert middleware.fail_open is False

    def test_fail_open_configured(self) -> None:
        """Test that fail_open can be set."""
        app = FastAPI()
        middleware = OPAMiddleware(app, fail_open=True)

        assert middleware.fail_open is True


class TestOPAMiddlewareDisabled:
    """Tests for OPA middleware when disabled."""

    def test_requests_pass_when_opa_disabled(self, client: TestClient) -> None:
        """Test that requests pass through when OPA is disabled."""
        # OPA is disabled in test settings, so this should work
        response = client.get("/api/v1/hello")

        assert response.status_code == 200


class TestOPAMiddlewareSkipPaths:
    """Tests for OPA middleware path skipping."""

    def test_health_endpoint_not_checked(self, client: TestClient) -> None:
        """Test that health endpoints are not checked by OPA."""
        response = client.get("/healthz")

        assert response.status_code == 200

    def test_metrics_endpoint_not_checked(self, client: TestClient) -> None:
        """Test that metrics endpoint is not checked by OPA."""
        response = client.get("/metrics")

        assert response.status_code == 200


class TestOPAInputBuilder:
    """Tests for OPA input document building."""

    def test_build_opa_input_structure(self) -> None:
        """Test that OPA input document has correct structure."""
        app = FastAPI()
        middleware = OPAMiddleware(app)

        # Create a mock request
        mock_request = MagicMock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/api/v1/resource"
        mock_request.query_params = {"filter": "active"}
        mock_request.headers = {"authorization": "Bearer test-token", "x-custom": "value"}

        # Create mock context
        ctx = RequestContext(
            trace_id="test-trace",
            tenant_id="test-tenant",
            region="us-east-1",
        )

        opa_input = middleware._build_opa_input(mock_request, ctx)

        # Verify structure
        assert "request" in opa_input
        assert "context" in opa_input
        assert "auth" in opa_input

        # Verify request data
        assert opa_input["request"]["method"] == "GET"
        assert opa_input["request"]["path"] == "/api/v1/resource"
        assert "api" in opa_input["request"]["path_parts"]
        assert "v1" in opa_input["request"]["path_parts"]
        assert "resource" in opa_input["request"]["path_parts"]

        # Verify context
        assert opa_input["context"]["trace_id"] == "test-trace"
        assert opa_input["context"]["tenant_id"] == "test-tenant"
        assert opa_input["context"]["region"] == "us-east-1"

        # Verify auth (token extracted from Bearer)
        assert opa_input["auth"]["token"] == "test-token" # noqa: S105

    def test_build_opa_input_no_auth_header(self) -> None:
        """Test OPA input when no auth header is present."""
        app = FastAPI()
        middleware = OPAMiddleware(app)

        mock_request = MagicMock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/test"
        mock_request.query_params = {}
        mock_request.headers = {}

        ctx = RequestContext(trace_id="test", tenant_id="default", region="us-east-1")

        opa_input = middleware._build_opa_input(mock_request, ctx)

        assert opa_input["auth"]["token"] == ""
