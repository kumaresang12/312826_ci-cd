"""
Request context middleware for correlation and tenant propagation.

This middleware extracts context information from request headers and
propagates it through the request lifecycle using context variables.
"""

import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.config import get_settings
from app.context import RequestContext, set_request_context


class ContextMiddleware(BaseHTTPMiddleware):
    """
    Middleware that extracts and propagates request context.

    Extracts the following from request headers:
    - X-Trace-ID / X-Request-ID: Distributed tracing correlation ID
    - X-Run-ID: Application-specific execution ID
    - X-Tenant-ID: Multi-tenant identifier
    - X-Region: Geographic region

    If headers are not present, generates or uses defaults from settings.
    """

    # Standard header names (case-insensitive in HTTP)
    TRACE_ID_HEADERS = ("x-trace-id", "x-request-id", "traceparent")
    RUN_ID_HEADER = "x-run-id"
    TENANT_ID_HEADER = "x-tenant-id"
    REGION_HEADER = "x-region"

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """
        Extract context from headers and propagate through request.

        Args:
            request: The incoming request
            call_next: The next middleware/handler in the chain

        Returns:
            Response: The response from downstream handlers
        """
        settings = get_settings()

        # Extract trace ID from headers (check multiple possible headers)
        trace_id = None
        for header in self.TRACE_ID_HEADERS:
            trace_id = request.headers.get(header)
            if trace_id:
                # Handle W3C traceparent format: extract trace-id portion
                if header == "traceparent" and "-" in trace_id:
                    parts = trace_id.split("-")
                    if len(parts) >= 2:
                        trace_id = parts[1]
                break

        if not trace_id:
            trace_id = str(uuid4())

        # Extract other context values
        run_id = request.headers.get(self.RUN_ID_HEADER)
        tenant_id = request.headers.get(
            self.TENANT_ID_HEADER, settings.default_tenant_id
        )
        region = request.headers.get(self.REGION_HEADER, settings.default_region)

        # Create and set request context
        context = RequestContext(
            trace_id=trace_id,
            run_id=run_id,
            tenant_id=tenant_id,
            region=region,
            extra={
                "path": request.url.path,
                "method": request.method,
            },
        )
        set_request_context(context)

        # Store start time for request duration calculation
        start_time = time.perf_counter()

        # Process request
        response = await call_next(request)

        # Add correlation headers to response
        response.headers["X-Trace-ID"] = trace_id
        if run_id:
            response.headers["X-Run-ID"] = run_id

        # Add timing header
        duration_ms = (time.perf_counter() - start_time) * 1000
        response.headers["X-Response-Time-Ms"] = f"{duration_ms:.2f}"

        return response
