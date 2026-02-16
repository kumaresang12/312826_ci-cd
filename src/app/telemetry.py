"""
OpenTelemetry instrumentation and telemetry setup.

This module configures OpenTelemetry for distributed tracing, metrics,
and integrates with the structured logging system.
"""

from typing import TYPE_CHECKING

from opentelemetry import metrics, trace

if TYPE_CHECKING:
    from fastapi import FastAPI

    from app.config import Settings
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.semconv.resource import ResourceAttributes
from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, generate_latest

from app.config import get_settings


def setup_telemetry() -> None:
    """
    Configure OpenTelemetry tracing and metrics.

    This function should be called once during application startup.
    It configures:
    - TracerProvider with OTLP exporter (or console for local dev)
    - MeterProvider for metrics
    - Auto-instrumentation for FastAPI, HTTPX, and logging
    """
    settings = get_settings()

    # Create resource with service information
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: settings.service_name,
        ResourceAttributes.SERVICE_VERSION: settings.service_version,
        ResourceAttributes.DEPLOYMENT_ENVIRONMENT: settings.environment,
    })

    # Setup tracing
    if settings.enable_tracing:
        _setup_tracing(resource, settings)

    # Setup metrics
    if settings.enable_metrics:
        _setup_metrics(resource, settings)


def _setup_tracing(resource: Resource, settings: "Settings") -> None:  # type: ignore[name-defined]
    """Configure OpenTelemetry tracing."""
    tracer_provider = TracerProvider(resource=resource)

    # Configure exporter based on settings
    if settings.otlp_endpoint:
        # Use OTLP exporter for production
        exporter = OTLPSpanExporter(
            endpoint=settings.otlp_endpoint,
            insecure=settings.otlp_insecure,
        )
    else:
        # Use console exporter for local development
        exporter = ConsoleSpanExporter()

    # Add span processor
    tracer_provider.add_span_processor(BatchSpanProcessor(exporter))

    # Set as global tracer provider
    trace.set_tracer_provider(tracer_provider)

    # Auto-instrument logging to include trace context
    LoggingInstrumentor().instrument(set_logging_format=True)

    # Auto-instrument HTTPX client
    HTTPXClientInstrumentor().instrument()


def _setup_metrics(resource: Resource, settings: "Settings") -> None:  # type: ignore[name-defined]
    """Configure OpenTelemetry metrics."""
    if settings.otlp_endpoint:
        # Use OTLP exporter for production
        exporter = OTLPMetricExporter(
            endpoint=settings.otlp_endpoint,
            insecure=settings.otlp_insecure,
        )
        reader = PeriodicExportingMetricReader(exporter, export_interval_millis=60000)
        meter_provider = MeterProvider(resource=resource, metric_readers=[reader])
        metrics.set_meter_provider(meter_provider)


def instrument_app(app: "FastAPI") -> None:  # type: ignore[name-defined]
    """
    Apply OpenTelemetry instrumentation to FastAPI app.

    Args:
        app: The FastAPI application instance
    """
    settings = get_settings()

    if settings.enable_tracing:
        FastAPIInstrumentor.instrument_app(
            app,
            excluded_urls="healthz,readyz,metrics",
        )


def get_prometheus_metrics() -> tuple[bytes, str]:
    """
    Get Prometheus metrics in exposition format.

    Returns:
        tuple: (metrics_bytes, content_type)
    """
    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST
