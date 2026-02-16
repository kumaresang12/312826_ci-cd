"""
Structured logging middleware with request/response logging.

This middleware provides structured JSON logging for all HTTP requests,
including required fields (tenant_id, region, trace_id) and timing information.
"""

import time
from collections.abc import Callable

import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.context import get_request_context

logger = structlog.get_logger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware that logs all HTTP requests and responses with structured data.

    Logs include:
    - Request method and path
    - Response status code
    - Request duration in milliseconds
    - Correlation IDs (trace_id, run_id)
    - Tenant context (tenant_id, region)
    - User agent and client IP
    """

    # Paths to exclude from logging (health checks, metrics)
    EXCLUDED_PATHS: set[str] = {"/healthz", "/readyz", "/metrics", "/openapi.json"}

    def __init__(
        self,
        app: Callable,
        exclude_paths: set[str] | None = None,
    ):
        """
        Initialize the logging middleware.

        Args:
            app: The ASGI application
            exclude_paths: Optional set of paths to exclude from logging
        """
        super().__init__(app)
        if exclude_paths:
            self.EXCLUDED_PATHS = self.EXCLUDED_PATHS.union(exclude_paths)

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """
        Log request and response with structured context.

        Args:
            request: The incoming request
            call_next: The next middleware/handler in the chain

        Returns:
            Response: The response from downstream handlers
        """
        # Skip logging for excluded paths
        if request.url.path in self.EXCLUDED_PATHS:
            return await call_next(request)

        # Get request context
        ctx = get_request_context()

        # Record start time
        start_time = time.perf_counter()

        # Extract client information
        client_ip = self._get_client_ip(request)
        user_agent = request.headers.get("user-agent", "")

        # Log request start
        logger.info(
            "request_started",
            trace_id=ctx.trace_id,
            run_id=ctx.run_id,
            tenant_id=ctx.tenant_id,
            region=ctx.region,
            method=request.method,
            path=request.url.path,
            query=str(request.query_params) if request.query_params else None,
            client_ip=client_ip,
            user_agent=user_agent,
        )

        # Process request and capture any exceptions
        response: Response | None = None
        exception_info: str | None = None

        try:
            response = await call_next(request)
        except Exception as exc:
            exception_info = str(exc)
            raise
        finally:
            # Calculate duration
            duration_ms = (time.perf_counter() - start_time) * 1000

            # Log request completion
            log_data = {
                "trace_id": ctx.trace_id,
                "run_id": ctx.run_id,
                "tenant_id": ctx.tenant_id,
                "region": ctx.region,
                "method": request.method,
                "path": request.url.path,
                "duration_ms": round(duration_ms, 2),
                "client_ip": client_ip,
            }

            if response:
                log_data["status_code"] = response.status_code

                if response.status_code >= 500:
                    logger.error("request_completed", **log_data)
                elif response.status_code >= 400:
                    logger.warning("request_completed", **log_data)
                else:
                    logger.info("request_completed", **log_data)
            elif exception_info:
                log_data["error"] = exception_info
                logger.error("request_failed", **log_data)

        return response  # type: ignore

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        """
        Extract client IP from request, handling proxies.

        Args:
            request: The incoming request

        Returns:
            str: The client IP address
        """
        # Check for forwarded headers (in order of preference)
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            # Take the first IP (original client)
            return forwarded_for.split(",")[0].strip()

        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip

        # Fall back to direct client
        if request.client:
            return request.client.host

        return "unknown"
