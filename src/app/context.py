"""
Request context management using context variables.

This module provides thread-safe context propagation for request-scoped
values like trace_id, tenant_id, and region across async operations.
"""

from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4


@dataclass
class RequestContext:
    """
    Request-scoped context containing correlation and tenant information.

    This context is propagated through the entire request lifecycle and
    is automatically included in logs and traces.

    Attributes:
        trace_id: Unique identifier for distributed tracing correlation
        run_id: Application-specific run/execution identifier
        tenant_id: Multi-tenant identifier
        region: Geographic region for the request
        extra: Additional context data as needed
    """
    trace_id: str = field(default_factory=lambda: str(uuid4()))
    run_id: str | None = None
    tenant_id: str = "default"
    region: str = "us-east-1"
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert context to dictionary for logging/serialization."""
        return {
            "trace_id": self.trace_id,
            "run_id": self.run_id,
            "tenant_id": self.tenant_id,
            "region": self.region,
            **self.extra,
        }


# Context variable for request-scoped context
# Using None as default to avoid mutable default (B039)
_request_context: ContextVar[RequestContext | None] = ContextVar(
    "request_context",
    default=None,
)


def get_request_context() -> RequestContext:
    """
    Get the current request context.

    Returns:
        RequestContext: The current request context, creates new one if not set
    """
    ctx = _request_context.get()
    if ctx is None:
        ctx = RequestContext()
        _request_context.set(ctx)
    return ctx


def set_request_context(context: RequestContext) -> None:
    """
    Set the current request context.

    Args:
        context: The request context to set
    """
    _request_context.set(context)


def reset_request_context() -> None:
    """Reset the request context to default values."""
    _request_context.set(RequestContext())
