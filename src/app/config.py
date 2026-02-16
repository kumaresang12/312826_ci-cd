"""
Application configuration management using Pydantic Settings.

This module provides centralized configuration for all application settings,
following the 12-factor app methodology for environment-based configuration.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    All settings can be overridden via environment variables.
    Environment variables should be prefixed with APP_ (e.g., APP_SERVICE_NAME).
    """
    model_config = SettingsConfigDict(
        env_prefix="APP_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Service identification
    service_name: str = Field(
        default="golden-fastapi-template",
        description="Name of the service for identification in logs and traces",
    )
    service_version: str = Field(
        default="1.0.0",
        description="Version of the service",
    )
    environment: Literal["local", "dev", "staging", "prod"] = Field(
        default="local",
        description="Deployment environment",
    )

    # Multi-tenancy context
    default_tenant_id: str = Field(
        default="default",
        description="Default tenant ID when not provided in request",
    )
    default_region: str = Field(
        default="us-east-1",
        description="Default region for the service",
    )

    # Server configuration
    # Binding to 0.0.0.0 is intentional for container deployments
    host: str = Field(default="0.0.0.0", description="Host to bind the server")  # noqa: S104
    port: int = Field(default=8000, description="Port to bind the server")
    debug: bool = Field(default=False, description="Enable debug mode")
    log_level: str = Field(default="INFO", description="Logging level")

    # OpenTelemetry configuration
    otlp_endpoint: str | None = Field(
        default=None,
        description="OTLP exporter endpoint (e.g., http://otel-collector:4317)",
    )
    otlp_insecure: bool = Field(
        default=True,
        description="Use insecure connection for OTLP exporter",
    )
    enable_tracing: bool = Field(
        default=True,
        description="Enable OpenTelemetry tracing",
    )
    enable_metrics: bool = Field(
        default=True,
        description="Enable Prometheus metrics",
    )

    # OPA (Open Policy Agent) configuration
    opa_enabled: bool = Field(
        default=False,
        description="Enable OPA policy enforcement",
    )
    opa_url: str = Field(
        default="http://localhost:8181",
        description="OPA server URL",
    )
    opa_policy_path: str = Field(
        default="/v1/data/authz/allow",
        description="OPA policy path for authorization decisions",
    )
    opa_timeout_seconds: float = Field(
        default=1.0,
        description="Timeout for OPA requests in seconds",
    )

    # Resilience configuration
    retry_max_attempts: int = Field(
        default=3,
        description="Maximum number of retry attempts",
    )
    retry_base_delay_seconds: float = Field(
        default=0.5,
        description="Base delay between retries in seconds",
    )
    circuit_breaker_failure_threshold: int = Field(
        default=5,
        description="Number of failures before circuit opens",
    )
    circuit_breaker_recovery_timeout: int = Field(
        default=30,
        description="Seconds before circuit attempts recovery",
    )


@lru_cache
def get_settings() -> Settings:
    """
    Get cached application settings.

    Uses LRU cache to ensure settings are only loaded once.
    Clear cache with get_settings.cache_clear() if needed during testing.

    Returns:
        Settings: Application settings instance
    """
    return Settings()
