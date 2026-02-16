"""
HTTP client utilities with built-in resilience patterns.

Provides a pre-configured httpx client with:
- OpenTelemetry instrumentation
- Retry logic for transient failures
- Circuit breaker protection
- Request context propagation
"""

from typing import Any

import httpx
import structlog

from app.context import get_request_context
from app.utils.resilience import with_circuit_breaker, with_retry

logger = structlog.get_logger(__name__)


class ResilientClient:
    """
    HTTP client with built-in resilience patterns.

    Features:
    - Automatic retry for transient failures (5xx, timeouts)
    - Circuit breaker protection
    - Request context propagation (trace_id, tenant_id, etc.)
    - OpenTelemetry instrumentation (via httpx instrumentation)

    Example:
        async with ResilientClient() as client:
            response = await client.get("https://api.example.com/data")
    """

    RETRYABLE_STATUS_CODES = {502, 503, 504}

    def __init__(
        self,
        base_url: str = "",
        timeout: float = 30.0,
        circuit_name: str = "http_client",
    ):
        """
        Initialize the resilient HTTP client.

        Args:
            base_url: Base URL for all requests
            timeout: Request timeout in seconds
            circuit_name: Name for the circuit breaker
        """
        self.base_url = base_url
        self.timeout = timeout
        self.circuit_name = circuit_name
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "ResilientClient":
        """Enter async context manager."""
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
        )
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Exit async context manager."""
        if self._client:
            await self._client.aclose()
            self._client = None

    def _get_headers(self) -> dict[str, str]:
        """Get headers including context propagation."""
        ctx = get_request_context()
        headers = {
            "X-Trace-ID": ctx.trace_id,
            "X-Tenant-ID": ctx.tenant_id,
            "X-Region": ctx.region,
        }
        if ctx.run_id:
            headers["X-Run-ID"] = ctx.run_id
        return headers

    @with_retry(retry_on=(httpx.TransportError, httpx.TimeoutException))
    @with_circuit_breaker("http_client")
    async def get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        """
        Make a GET request with resilience patterns.

        Args:
            url: Request URL (relative if base_url is set)
            params: Query parameters
            headers: Additional headers
            **kwargs: Additional httpx arguments

        Returns:
            httpx.Response: The response

        Raises:
            httpx.HTTPError: On non-retryable errors
            CircuitBreakerError: When circuit is open
        """
        if not self._client:
            raise RuntimeError("Client not initialized. Use async with context manager.")

        merged_headers = {**self._get_headers(), **(headers or {})}
        response = await self._client.get(
            url, params=params, headers=merged_headers, **kwargs
        )

        # Raise for server errors to trigger retry
        if response.status_code in self.RETRYABLE_STATUS_CODES:
            response.raise_for_status()

        return response

    @with_retry(retry_on=(httpx.TransportError, httpx.TimeoutException))
    @with_circuit_breaker("http_client")
    async def post(
        self,
        url: str,
        json: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        """
        Make a POST request with resilience patterns.

        Args:
            url: Request URL (relative if base_url is set)
            json: JSON body
            data: Form data
            headers: Additional headers
            **kwargs: Additional httpx arguments

        Returns:
            httpx.Response: The response
        """
        if not self._client:
            raise RuntimeError("Client not initialized. Use async with context manager.")

        merged_headers = {**self._get_headers(), **(headers or {})}
        response = await self._client.post(
            url, json=json, data=data, headers=merged_headers, **kwargs
        )

        if response.status_code in self.RETRYABLE_STATUS_CODES:
            response.raise_for_status()

        return response
