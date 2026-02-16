"""
Hello World API endpoints.

This module provides example endpoints demonstrating best practices
for API design, documentation, and context propagation.
"""

import structlog
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.context import get_request_context

router = APIRouter(prefix="/api/v1", tags=["Hello"])
logger = structlog.get_logger(__name__)


class HelloRequest(BaseModel):
    """Request model for personalized greeting."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Name of the person to greet",
        json_schema_extra={"example": "World"},
    )
    greeting: str = Field(
        default="Hello",
        max_length=50,
        description="Custom greeting phrase",
        json_schema_extra={"example": "Hello"},
    )


class HelloResponse(BaseModel):
    """Response model for greeting endpoint."""

    message: str = Field(
        ...,
        description="The greeting message",
        json_schema_extra={"example": "Hello, World!"},
    )
    trace_id: str = Field(
        ...,
        description="Request trace ID for correlation",
    )
    tenant_id: str = Field(
        ...,
        description="Tenant ID from request context",
    )
    region: str = Field(
        ...,
        description="Region from request context",
    )


class ContextResponse(BaseModel):
    """Response model showing full request context."""

    trace_id: str
    run_id: str | None
    tenant_id: str
    region: str
    path: str
    method: str


@router.get(
    "/hello",
    response_model=HelloResponse,
    summary="Say hello",
    description="Returns a simple hello world greeting with request context.",
)
async def hello_world(
    name: str = Query(
        default="World",
        description="Name to greet",
        max_length=100,
    ),
) -> HelloResponse:
    """
    Simple hello world endpoint.

    Demonstrates:
    - Query parameter handling
    - Context propagation in responses
    - Structured logging with context

    Args:
        name: Name to include in the greeting

    Returns:
        HelloResponse: Greeting with context information
    """
    ctx = get_request_context()

    # Structured log with automatic context injection
    logger.info(
        "hello_requested",
        name=name,
    )

    return HelloResponse(
        message=f"Hello, {name}!",
        trace_id=ctx.trace_id,
        tenant_id=ctx.tenant_id,
        region=ctx.region,
    )


@router.post(
    "/hello",
    response_model=HelloResponse,
    summary="Say hello (POST)",
    description="Returns a personalized greeting based on request body.",
)
async def hello_post(request: HelloRequest) -> HelloResponse:
    """
    Hello endpoint with request body.

    Demonstrates:
    - Request body validation with Pydantic
    - Custom greeting messages
    - Context propagation

    Args:
        request: The greeting request with name and optional custom greeting

    Returns:
        HelloResponse: Personalized greeting with context
    """
    ctx = get_request_context()

    logger.info(
        "hello_requested",
        name=request.name,
        greeting=request.greeting,
    )

    return HelloResponse(
        message=f"{request.greeting}, {request.name}!",
        trace_id=ctx.trace_id,
        tenant_id=ctx.tenant_id,
        region=ctx.region,
    )


@router.get(
    "/context",
    response_model=ContextResponse,
    summary="Get request context",
    description="Returns the full request context for debugging and testing.",
)
async def get_context() -> ContextResponse:
    """
    Debug endpoint to inspect request context.

    Useful for testing context propagation and verifying
    that headers are being correctly extracted.

    Returns:
        ContextResponse: Full request context
    """
    ctx = get_request_context()

    return ContextResponse(
        trace_id=ctx.trace_id,
        run_id=ctx.run_id,
        tenant_id=ctx.tenant_id,
        region=ctx.region,
        path=ctx.extra.get("path", ""),
        method=ctx.extra.get("method", ""),
    )
