# =============================================================================
# Build stage - Install dependencies
# =============================================================================
FROM python:3.11-slim AS builder

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install dependencies
WORKDIR /build
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --upgrade pip setuptools wheel && \
    pip install .

# =============================================================================
# Production stage - Runtime image
# =============================================================================
FROM python:3.11-slim AS production

# Labels for container metadata
LABEL org.opencontainers.image.title="Golden FastAPI Template" \
      org.opencontainers.image.description="Production-ready FastAPI application template" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.vendor="Platform Team"

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    # App configuration
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    APP_ENVIRONMENT=prod \
    APP_LOG_LEVEL=INFO \
    # Path configuration
    PATH="/opt/venv/bin:$PATH"

# Create non-root user for security
RUN groupadd --gid 1000 appuser && \
    useradd --uid 1000 --gid appuser --shell /bin/bash --create-home appuser

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv

# Set working directory
WORKDIR /app

# Copy application code
COPY --chown=appuser:appuser src/ ./src/

# Switch to non-root user
USER appuser

# Expose application port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:8000/healthz', timeout=5).raise_for_status()"

# Run application with uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

# =============================================================================
# Development stage - For local development with hot reload
# =============================================================================
FROM production AS development

USER root

# Install development dependencies
RUN pip install pytest pytest-cov pytest-asyncio httpx ruff mypy

# Switch back to non-root user
USER appuser

# Development command with hot reload
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
