"""
Unit tests for resilience patterns (retry and circuit breaker).

Tests the retry decorator, circuit breaker functionality, and combined patterns.
"""

import pytest
from circuitbreaker import CircuitBreakerError

from app.utils import (
    CircuitBreakerOpenError as ExportedCBError,
)
from app.utils import (
    circuit_breaker as exported_cb,
)
from app.utils import (
    with_circuit_breaker as exported_wcb,
)
from app.utils import (
    with_retry as exported_wr,
)
from app.utils.resilience import (
    CircuitBreakerOpenError,
    circuit_breaker,
    with_circuit_breaker,
    with_resilience,
    with_retry,
)


class TestRetryDecorator:
    """Tests for the with_retry decorator."""

    def test_sync_function_succeeds_first_try(self) -> None:
        """Test sync function that succeeds on first attempt."""
        call_count = 0

        @with_retry(max_attempts=3, retry_on=(ValueError,))
        def sync_func() -> str:
            nonlocal call_count
            call_count += 1
            return "success"

        result = sync_func()
        assert result == "success"
        assert call_count == 1

    def test_sync_function_retries_on_error(self) -> None:
        """Test sync function retries on configured exception."""
        call_count = 0

        @with_retry(max_attempts=3, base_delay=0.01, retry_on=(ValueError,))
        def failing_func() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Temporary error")
            return "success"

        result = failing_func()
        assert result == "success"
        assert call_count == 3

    def test_sync_function_fails_after_max_attempts(self) -> None:
        """Test sync function fails after exhausting retries."""
        call_count = 0

        @with_retry(max_attempts=2, base_delay=0.01, retry_on=(ValueError,))
        def always_fails() -> str:
            nonlocal call_count
            call_count += 1
            raise ValueError("Permanent error")

        with pytest.raises(ValueError):
            always_fails()

        assert call_count == 2

    @pytest.mark.asyncio
    async def test_async_function_succeeds_first_try(self) -> None:
        """Test async function that succeeds on first attempt."""
        call_count = 0

        @with_retry(max_attempts=3, retry_on=(ValueError,))
        async def async_func() -> str:
            nonlocal call_count
            call_count += 1
            return "async success"

        result = await async_func()
        assert result == "async success"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_async_function_retries_on_error(self) -> None:
        """Test async function retries on configured exception."""
        call_count = 0

        @with_retry(max_attempts=3, base_delay=0.01, retry_on=(ValueError,))
        async def async_failing() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("Temp error")
            return "recovered"

        result = await async_failing()
        assert result == "recovered"
        assert call_count == 2

    def test_non_retryable_exception_not_retried(self) -> None:
        """Test that non-configured exceptions are not retried."""
        call_count = 0

        @with_retry(max_attempts=3, retry_on=(ValueError,))
        def raises_type_error() -> str:
            nonlocal call_count
            call_count += 1
            raise TypeError("Not retryable")

        with pytest.raises(TypeError):
            raises_type_error()

        assert call_count == 1  # No retry for TypeError


class TestCircuitBreaker:
    """Tests for circuit breaker functionality."""

    def test_circuit_breaker_creates_instance(self) -> None:
        """Test circuit_breaker function creates a CircuitBreaker."""
        cb = circuit_breaker("test_circuit")
        assert cb is not None
        assert cb.name == "test_circuit"

    def test_circuit_breaker_custom_thresholds(self) -> None:
        """Test circuit_breaker with custom configuration."""
        cb = circuit_breaker(
            "custom_circuit",
            failure_threshold=10,
            recovery_timeout=120,
        )
        assert cb is not None
        assert cb.name == "custom_circuit"

    def test_circuit_breaker_open_error_exported(self) -> None:
        """Test that CircuitBreakerOpenError is properly exported."""
        assert CircuitBreakerOpenError is CircuitBreakerError


class TestWithCircuitBreaker:
    """Tests for the with_circuit_breaker decorator."""

    @pytest.mark.asyncio
    async def test_decorated_function_works(self) -> None:
        """Test function decorated with circuit breaker works normally."""

        @with_circuit_breaker("test_cb")
        async def normal_func() -> str:
            return "works"

        result = await normal_func()
        assert result == "works"

    def test_sync_decorated_function_works(self) -> None:
        """Test sync function decorated with circuit breaker."""

        @with_circuit_breaker("sync_cb")
        def sync_func() -> str:
            return "sync works"

        result = sync_func()
        assert result == "sync works"


class TestCombinedPatterns:
    """Tests for combining retry and circuit breaker patterns."""

    @pytest.mark.asyncio
    async def test_retry_with_circuit_breaker(self) -> None:
        """Test combining retry and circuit breaker decorators."""
        call_count = 0

        @with_retry(max_attempts=2, base_delay=0.01, retry_on=(ValueError,))
        @with_circuit_breaker("combined_test")
        async def combined_func() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("Retry me")
            return "combined success"

        result = await combined_func()
        assert result == "combined success"
        assert call_count == 2


class TestWithResilience:
    """Tests for the with_resilience combined decorator."""

    @pytest.mark.asyncio
    async def test_with_resilience_decorator(self) -> None:
        """Test with_resilience combines retry and circuit breaker."""
        call_count = 0

        @with_resilience("resilience_test", max_retry_attempts=2)
        async def resilient_func() -> str:
            nonlocal call_count
            call_count += 1
            return "resilient"

        result = await resilient_func()
        assert result == "resilient"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_with_resilience_retries_on_failure(self) -> None:
        """Test with_resilience retries transient failures."""
        call_count = 0

        @with_resilience("resilience_retry_test", max_retry_attempts=3)
        async def sometimes_fails() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise Exception("Transient failure")
            return "recovered"

        result = await sometimes_fails()
        assert result == "recovered"


class TestExports:
    """Test that utils __init__.py exports work correctly."""

    def test_exports_match(self) -> None:
        """Test that exported symbols match the source module."""
        assert ExportedCBError is CircuitBreakerOpenError
        assert exported_cb is circuit_breaker
        assert exported_wcb is with_circuit_breaker
        assert exported_wr is with_retry
