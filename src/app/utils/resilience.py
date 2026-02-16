"""
Resilience patterns library - Retry and Circuit Breaker.

This module provides standardized resilience patterns for external service calls:
- Retry with exponential backoff using tenacity
- Circuit breaker pattern using circuitbreaker

These patterns help improve application reliability by handling transient
failures and preventing cascade failures.
"""

import asyncio
import functools
from collections.abc import Callable
from typing import ParamSpec, TypeVar

import structlog
from circuitbreaker import CircuitBreaker, CircuitBreakerError
from tenacity import (
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings
from app.context import get_request_context

logger = structlog.get_logger(__name__)

P = ParamSpec("P")
R = TypeVar("R")


# Re-export for convenience
CircuitBreakerOpenError = CircuitBreakerError


def with_retry(
    max_attempts: int | None = None,
    base_delay: float | None = None,
    max_delay: float = 30.0,
    retry_on: tuple[type[Exception], ...] = (Exception,),
    reraise: bool = True,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """
    Decorator for adding retry logic with exponential backoff.

    Uses tenacity library for robust retry functionality.
    Configuration defaults are loaded from application settings.

    Args:
        max_attempts: Maximum number of retry attempts (default from settings)
        base_delay: Initial delay in seconds between retries (default from settings)
        max_delay: Maximum delay in seconds between retries
        retry_on: Tuple of exception types that trigger retry
        reraise: Whether to reraise the exception after all retries fail

    Returns:
        Decorator function

    Example:
        @with_retry(max_attempts=3, retry_on=(httpx.HTTPError,))
        async def call_external_api():
            ...
    """
    settings = get_settings()
    attempts = max_attempts or settings.retry_max_attempts
    delay = base_delay or settings.retry_base_delay_seconds

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        async def async_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            ctx = get_request_context()
            last_exception: Exception | None = None

            for attempt in Retrying(
                stop=stop_after_attempt(attempts),
                wait=wait_exponential(multiplier=delay, max=max_delay),
                retry=retry_if_exception_type(retry_on),
                reraise=reraise,
            ):
                with attempt:
                    try:
                        return await func(*args, **kwargs)  # type: ignore
                    except retry_on as exc:
                        last_exception = exc
                        logger.warning(
                            "retry_attempt",
                            trace_id=ctx.trace_id,
                            function=func.__name__,
                            attempt=attempt.retry_state.attempt_number,
                            max_attempts=attempts,
                            error=str(exc),
                        )
                        raise

            # This shouldn't be reached, but for type safety
            if last_exception:
                raise last_exception
            raise RuntimeError("Unexpected retry state")

        @functools.wraps(func)
        def sync_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            ctx = get_request_context()
            last_exception: Exception | None = None

            for attempt in Retrying(
                stop=stop_after_attempt(attempts),
                wait=wait_exponential(multiplier=delay, max=max_delay),
                retry=retry_if_exception_type(retry_on),
                reraise=reraise,
            ):
                with attempt:
                    try:
                        return func(*args, **kwargs)
                    except retry_on as exc:
                        last_exception = exc
                        logger.warning(
                            "retry_attempt",
                            trace_id=ctx.trace_id,
                            function=func.__name__,
                            attempt=attempt.retry_state.attempt_number,
                            max_attempts=attempts,
                            error=str(exc),
                        )
                        raise

            if last_exception:
                raise last_exception
            raise RuntimeError("Unexpected retry state")

        # Return appropriate wrapper based on function type
        if asyncio.iscoroutinefunction(func):
            return async_wrapper  # type: ignore
        return sync_wrapper  # type: ignore

    return decorator


def circuit_breaker(
    name: str,
    failure_threshold: int | None = None,
    recovery_timeout: int | None = None,
    expected_exception: type[Exception] = Exception,
) -> CircuitBreaker:
    """
    Create a circuit breaker instance with standard configuration.

    Circuit breaker prevents repeated calls to failing services,
    allowing them time to recover.

    States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Service is failing, requests are blocked
    - HALF-OPEN: Testing if service has recovered

    Args:
        name: Unique name for this circuit breaker
        failure_threshold: Number of failures before opening circuit
        recovery_timeout: Seconds before attempting recovery
        expected_exception: Exception type that counts as failure

    Returns:
        CircuitBreaker: Configured circuit breaker instance

    Example:
        api_breaker = circuit_breaker("external_api", failure_threshold=5)

        @api_breaker
        async def call_external_api():
            ...
    """
    settings = get_settings()
    threshold = failure_threshold or settings.circuit_breaker_failure_threshold
    timeout = recovery_timeout or settings.circuit_breaker_recovery_timeout

    return CircuitBreaker(
        name=name,
        failure_threshold=threshold,
        recovery_timeout=timeout,
        expected_exception=expected_exception,
    )


def with_circuit_breaker(
    name: str,
    failure_threshold: int | None = None,
    recovery_timeout: int | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """
    Decorator for adding circuit breaker protection.

    Wraps a function with circuit breaker logic that tracks failures
    and prevents calls when the circuit is open.

    Args:
        name: Unique name for this circuit breaker
        failure_threshold: Number of failures before opening circuit
        recovery_timeout: Seconds before attempting recovery

    Returns:
        Decorator function

    Example:
        @with_circuit_breaker("payment_service")
        async def process_payment():
            ...
    """
    cb = circuit_breaker(
        name=name,
        failure_threshold=failure_threshold,
        recovery_timeout=recovery_timeout,
    )

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        async def async_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            ctx = get_request_context()
            try:
                with cb:
                    return await func(*args, **kwargs)  # type: ignore
            except CircuitBreakerError:
                logger.error(
                    "circuit_breaker_open",
                    trace_id=ctx.trace_id,
                    circuit_name=name,
                    function=func.__name__,
                )
                raise

        @functools.wraps(func)
        def sync_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            ctx = get_request_context()
            try:
                with cb:
                    return func(*args, **kwargs)
            except CircuitBreakerError:
                logger.error(
                    "circuit_breaker_open",
                    trace_id=ctx.trace_id,
                    circuit_name=name,
                    function=func.__name__,
                )
                raise

        if asyncio.iscoroutinefunction(func):
            return async_wrapper  # type: ignore
        return sync_wrapper  # type: ignore

    return decorator


# Convenience function to combine retry and circuit breaker
def with_resilience(
    circuit_name: str,
    max_retry_attempts: int | None = None,
    failure_threshold: int | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """
    Decorator combining retry and circuit breaker patterns.

    The retry logic is applied inside the circuit breaker, meaning:
    - Retries happen first for transient failures
    - If retries are exhausted, the failure counts toward circuit breaker
    - When circuit opens, requests fail fast without retry

    Args:
        circuit_name: Unique name for the circuit breaker
        max_retry_attempts: Maximum retry attempts
        failure_threshold: Failures before circuit opens

    Returns:
        Decorator function

    Example:
        @with_resilience("external_api")
        async def call_external_api():
            ...
    """
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        # Apply retry first (inner), then circuit breaker (outer)
        retried = with_retry(max_attempts=max_retry_attempts)(func)
        return with_circuit_breaker(
            name=circuit_name,
            failure_threshold=failure_threshold,
        )(retried)

    return decorator
