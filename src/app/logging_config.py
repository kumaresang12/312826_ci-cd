"""
Structured logging configuration using structlog.

This module sets up structured JSON logging with automatic inclusion
of required fields (tenant_id, region, trace_id) from request context.
"""

import logging
import sys
from typing import Any

import structlog
from opentelemetry import trace

from app.config import get_settings


def add_trace_context(
    logger: logging.Logger, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """
    Processor to add OpenTelemetry trace context to log entries.

    Args:
        logger: The logger instance
        method_name: The logging method name
        event_dict: The structured log event

    Returns:
        dict: Updated event dict with trace context
    """
    span = trace.get_current_span()
    if span.is_recording():
        ctx = span.get_span_context()
        if ctx.is_valid:
            event_dict["trace_id"] = format(ctx.trace_id, "032x")
            event_dict["span_id"] = format(ctx.span_id, "016x")
    return event_dict


def add_request_context(
    logger: logging.Logger, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """
    Processor to add request context fields to log entries.

    Adds tenant_id, region, and run_id from the current request context
    if they're not already present in the event.

    Args:
        logger: The logger instance
        method_name: The logging method name
        event_dict: The structured log event

    Returns:
        dict: Updated event dict with request context
    """
    # Import here to avoid circular imports
    from app.context import get_request_context

    try:
        ctx = get_request_context()

        # Only add if not already present (explicit values take precedence)
        if "tenant_id" not in event_dict:
            event_dict["tenant_id"] = ctx.tenant_id
        if "region" not in event_dict:
            event_dict["region"] = ctx.region
        if "trace_id" not in event_dict:
            event_dict["trace_id"] = ctx.trace_id
        if "run_id" not in event_dict and ctx.run_id:
            event_dict["run_id"] = ctx.run_id
    except LookupError:
        # Context variable not set, skip adding context
        pass

    return event_dict


def add_service_context(
    logger: logging.Logger, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """
    Processor to add service identification to log entries.

    Args:
        logger: The logger instance
        method_name: The logging method name
        event_dict: The structured log event

    Returns:
        dict: Updated event dict with service context
    """
    settings = get_settings()
    event_dict["service"] = settings.service_name
    event_dict["version"] = settings.service_version
    event_dict["environment"] = settings.environment
    return event_dict


def setup_logging() -> None:
    """
    Configure structured logging for the application.

    Sets up structlog with JSON output and integrates with Python's
    standard logging module. Includes custom processors for adding
    required context fields.
    """
    settings = get_settings()

    # Determine if we should use pretty console output (local dev)
    use_pretty = settings.environment == "local" and settings.debug

    # Shared processors
    shared_processors: list[structlog.typing.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        add_service_context,
        add_request_context,
        add_trace_context,
    ]

    if use_pretty:
        # Pretty console output for local development
        processors = [
            *shared_processors,
            structlog.dev.ConsoleRenderer(colors=True),
        ]
    else:
        # JSON output for production
        processors = [
            *shared_processors,
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ]

    # Configure structlog
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Configure standard logging to use structlog
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level.upper()),
    )

    # Silence noisy loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
