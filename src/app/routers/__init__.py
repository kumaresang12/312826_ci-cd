"""Routers package for API endpoints."""

from app.routers.health import router as health_router
from app.routers.hello import router as hello_router

__all__ = ["health_router", "hello_router"]
