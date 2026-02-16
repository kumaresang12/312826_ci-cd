"""
FastAPI Application Entry Point.

This is the main application module that creates and configures the FastAPI
application with all middleware, routers, and observability features.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.logging_config import setup_logging
from app.middleware import ContextMiddleware, LoggingMiddleware, OPAMiddleware
from app.routers import health_router, hello_router
from app.telemetry import instrument_app, setup_telemetry

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager.

    Handles startup and shutdown events for the application.
    Use this for initializing and cleaning up resources like
    database connections, cache clients, etc.
    """
    settings = get_settings()

    # Startup
    logger.info(
        "application_starting",
        service=settings.service_name,
        version=settings.service_version,
        environment=settings.environment,
    )

    # Initialize telemetry
    setup_telemetry()

    # Add your startup logic here:
    # - Database connection pool
    # - Cache client
    # - Background task scheduler

    yield

    # Shutdown
    logger.info(
        "application_shutting_down",
        service=settings.service_name,
    )

    # Add your cleanup logic here:
    # - Close database connections
    # - Flush metrics
    # - Cancel background tasks


def create_app() -> FastAPI:
    """
    Application factory.

    Creates and configures the FastAPI application with all
    middleware, routers, and instrumentation.

    Returns:
        FastAPI: Configured application instance
    """
    settings = get_settings()

    # Setup structured logging first
    setup_logging()

    # Create FastAPI app
    app = FastAPI(
        title="Golden FastAPI Template",
        description=(
            "A production-ready FastAPI application template with "
            "observability, security, and resilience patterns."
        ),
        version=settings.service_version,
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        openapi_url="/openapi.json" if settings.debug else None,
        lifespan=lifespan,
    )

    # Add middleware (order matters - first added is outermost)
    # 1. CORS middleware (outermost)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Trace-ID", "X-Response-Time-Ms"],
    )

    # 2. OPA middleware (policy enforcement)
    app.add_middleware(OPAMiddleware, fail_open=False)

    # 3. Logging middleware (request/response logging)
    app.add_middleware(LoggingMiddleware)

    # 4. Context middleware (innermost - sets up context for other middleware)
    app.add_middleware(ContextMiddleware)

    # Register routers
    app.include_router(health_router)  # /healthz, /readyz, /metrics
    app.include_router(hello_router)   # /api/v1/hello, etc.

    # Apply OpenTelemetry instrumentation
    instrument_app(app)

    return app


# Create app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )
