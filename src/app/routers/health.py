"""
Health check and observability endpoints.

Provides standard Kubernetes health check endpoints:
- /healthz - Liveness probe (is the application running?)
- /readyz  - Readiness probe (is the application ready to serve traffic?)
- /metrics - Prometheus metrics endpoint
"""

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.config import get_settings
from app.telemetry import get_prometheus_metrics

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Response model for health check endpoints."""

    status: str
    service: str
    version: str
    environment: str


class ReadinessResponse(HealthResponse):
    """Response model for readiness check with dependency status."""

    checks: dict[str, bool] = {}


@router.get(
    "/healthz",
    response_model=HealthResponse,
    summary="Liveness probe",
    description="Kubernetes liveness probe endpoint. Returns 200 if the application is running.",
)
async def liveness() -> HealthResponse:
    """
    Liveness probe endpoint.

    Returns 200 OK if the application process is running.
    This endpoint should NOT check external dependencies.
    If this fails, Kubernetes will restart the pod.

    Returns:
        HealthResponse: Basic health status
    """
    settings = get_settings()
    return HealthResponse(
        status="healthy",
        service=settings.service_name,
        version=settings.service_version,
        environment=settings.environment,
    )


@router.get(
    "/readyz",
    response_model=ReadinessResponse,
    summary="Readiness probe",
    description="Kubernetes readiness probe. Returns 200 if ready to serve traffic.",
    responses={
        503: {"description": "Service not ready"},
    },
)
async def readiness(response: Response) -> ReadinessResponse:
    """
    Readiness probe endpoint.

    Checks if the application is ready to receive traffic.
    This should verify critical dependencies are available.
    If this fails, Kubernetes will stop sending traffic to the pod.

    Returns:
        ReadinessResponse: Health status with dependency checks
    """
    settings = get_settings()

    # Perform dependency checks
    checks: dict[str, bool] = {}

    # Add your dependency checks here
    # Example: Database, cache, external services
    # checks["database"] = await check_database_connection()
    # checks["cache"] = await check_cache_connection()

    # For now, just indicate the app is ready
    checks["application"] = True

    # If OPA is enabled, we could check OPA connectivity
    if settings.opa_enabled:
        # Placeholder for OPA health check
        checks["opa"] = True  # TODO: Implement actual OPA health check

    # Determine overall readiness
    is_ready = all(checks.values())

    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        service=settings.service_name,
        version=settings.service_version,
        environment=settings.environment,
        checks=checks,
    )


@router.get(
    "/metrics",
    summary="Prometheus metrics",
    description="Prometheus metrics endpoint for observability.",
    response_class=Response,
)
async def metrics() -> Response:
    """
    Prometheus metrics endpoint.

    Returns metrics in Prometheus exposition format.
    This endpoint is typically scraped by Prometheus/Victoria Metrics.

    Returns:
        Response: Prometheus metrics in text format
    """
    metrics_bytes, content_type = get_prometheus_metrics()
    return Response(
        content=metrics_bytes,
        media_type=content_type,
    )
