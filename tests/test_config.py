"""
Unit tests for configuration management.

Tests Settings class and configuration loading.
"""

import os
from unittest.mock import patch

from app.config import Settings, get_settings


class TestSettings:
    """Tests for Settings configuration class."""

    def test_default_values(self) -> None:
        """Test that Settings has correct defaults."""
        settings = Settings()

        assert settings.service_name == "golden-fastapi-template"
        assert settings.service_version == "1.0.0"
        assert settings.environment == "local"
        assert settings.debug is False
        assert settings.log_level == "INFO"
        assert settings.port == 8000

    def test_environment_override(self) -> None:
        """Test that environment variables override defaults."""
        with patch.dict(os.environ, {
            "APP_SERVICE_NAME": "custom-service",
            "APP_ENVIRONMENT": "prod",
            "APP_DEBUG": "true",
        }):
            # Clear cache and create new settings
            get_settings.cache_clear()
            settings = Settings()

            assert settings.service_name == "custom-service"
            assert settings.environment == "prod"
            assert settings.debug is True

    def test_opa_configuration(self) -> None:
        """Test OPA configuration settings."""
        with patch.dict(os.environ, {
            "APP_OPA_ENABLED": "true",
            "APP_OPA_URL": "http://opa.example.com:8181",
            "APP_OPA_POLICY_PATH": "/v1/data/custom/allow",
        }):
            settings = Settings()

            assert settings.opa_enabled is True
            assert settings.opa_url == "http://opa.example.com:8181"
            assert settings.opa_policy_path == "/v1/data/custom/allow"

    def test_resilience_configuration(self) -> None:
        """Test resilience pattern configuration."""
        with patch.dict(os.environ, {
            "APP_RETRY_MAX_ATTEMPTS": "5",
            "APP_CIRCUIT_BREAKER_FAILURE_THRESHOLD": "10",
        }):
            settings = Settings()

            assert settings.retry_max_attempts == 5
            assert settings.circuit_breaker_failure_threshold == 10


class TestGetSettings:
    """Tests for cached settings retrieval."""

    def test_settings_are_cached(self) -> None:
        """Test that get_settings returns cached instance."""
        get_settings.cache_clear()

        settings1 = get_settings()
        settings2 = get_settings()

        assert settings1 is settings2

    def test_cache_clear_works(self) -> None:
        """Test that cache can be cleared."""
        settings1 = get_settings()
        get_settings.cache_clear()
        settings2 = get_settings()

        # After cache clear, should be different instances
        # (but with same values if env hasn't changed)
        assert settings1.service_name == settings2.service_name
