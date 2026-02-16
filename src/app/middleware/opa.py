"""
Open Policy Agent (OPA) middleware for policy-based authorization.

This middleware integrates with OPA to enforce authorization policies
on incoming requests. It can be configured to skip certain paths and
handles OPA unavailability gracefully based on configuration.
"""

from collections.abc import Callable
from typing import Any

import httpx
import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import get_settings
from app.context import get_request_context

logger = structlog.get_logger(__name__)


class OPAMiddleware(BaseHTTPMiddleware):
    """
    Middleware that enforces OPA policy decisions on requests.

    Configuration via environment variables:
    - APP_OPA_ENABLED: Enable/disable OPA enforcement
    - APP_OPA_URL: OPA server URL
    - APP_OPA_POLICY_PATH: Path to the policy endpoint
    - APP_OPA_TIMEOUT_SECONDS: Request timeout

    The middleware sends request context to OPA and expects a boolean
    decision. If OPA denies the request, returns 403 Forbidden.
    """

    # Paths to skip policy checks (health checks, metrics)
    SKIP_PATHS: set[str] = {
        "/healthz",
        "/readyz",
        "/metrics",
        "/openapi.json",
        "/docs",
        "/redoc",
    }

    def __init__(
        self,
        app: Callable,
        skip_paths: set[str] | None = None,
        fail_open: bool = False,
    ):
        """
        Initialize the OPA middleware.

        Args:
            app: The ASGI application
            skip_paths: Additional paths to skip policy checks
            fail_open: If True, allow requests when OPA is unavailable
        """
        super().__init__(app)
        if skip_paths:
            self.SKIP_PATHS = self.SKIP_PATHS.union(skip_paths)
        self.fail_open = fail_open
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client for OPA requests."""
        if self._client is None:
            settings = get_settings()
            self._client = httpx.AsyncClient(
                base_url=settings.opa_url,
                timeout=settings.opa_timeout_seconds,
            )
        return self._client

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """
        Check OPA policy before processing request.

        Args:
            request: The incoming request
            call_next: The next middleware/handler in the chain

        Returns:
            Response: The response or 403 if policy denies
        """
        settings = get_settings()

        # Skip if OPA is disabled
        if not settings.opa_enabled:
            return await call_next(request)

        # Skip for excluded paths
        if request.url.path in self.SKIP_PATHS:
            return await call_next(request)

        # Check policy
        allowed = await self._check_policy(request)

        if not allowed:
            ctx = get_request_context()
            logger.warning(
                "opa_denied",
                trace_id=ctx.trace_id,
                tenant_id=ctx.tenant_id,
                path=request.url.path,
                method=request.method,
            )
            return JSONResponse(
                status_code=403,
                content={
                    "error": "Forbidden",
                    "message": "Request denied by policy",
                    "trace_id": ctx.trace_id,
                },
            )

        return await call_next(request)

    async def _check_policy(self, request: Request) -> bool:
        """
        Query OPA for policy decision.

        Args:
            request: The incoming request

        Returns:
            bool: True if request is allowed, False otherwise
        """
        settings = get_settings()
        ctx = get_request_context()

        # Build input document for OPA
        opa_input = self._build_opa_input(request, ctx)

        try:
            client = await self._get_client()
            response = await client.post(
                settings.opa_policy_path,
                json={"input": opa_input},
            )

            if response.status_code != 200:
                logger.error(
                    "opa_error",
                    trace_id=ctx.trace_id,
                    status_code=response.status_code,
                    response=response.text,
                )
                return self.fail_open

            result = response.json()
            # OPA returns {"result": true/false} for boolean policies
            return result.get("result", False)

        except httpx.TimeoutException:
            logger.error(
                "opa_timeout",
                trace_id=ctx.trace_id,
                url=settings.opa_url,
            )
            return self.fail_open

        except httpx.RequestError as exc:
            logger.error(
                "opa_connection_error",
                trace_id=ctx.trace_id,
                error=str(exc),
            )
            return self.fail_open

    def _build_opa_input(self, request: Request, ctx: Any) -> dict[str, Any]:
        """
        Build the input document for OPA policy evaluation.

        Override this method to customize the input sent to OPA.

        Args:
            request: The incoming request
            ctx: The request context

        Returns:
            dict: The OPA input document
        """
        # Extract authorization header
        auth_header = request.headers.get("authorization", "")

        return {
            "request": {
                "method": request.method,
                "path": request.url.path,
                "path_parts": [p for p in request.url.path.split("/") if p],
                "query": dict(request.query_params),
                "headers": dict(request.headers),
            },
            "context": {
                "trace_id": ctx.trace_id,
                "tenant_id": ctx.tenant_id,
                "region": ctx.region,
            },
            "auth": {
                "token": auth_header.replace("Bearer ", "") if auth_header else "",
            },
        }
