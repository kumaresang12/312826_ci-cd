# Golden FastAPI Template 🚀

A production-ready Python FastAPI application template implementing enterprise best practices for observability, security, and resilience.

## ✨ Features

| Category | Feature | Description |
|----------|---------|-------------|
| **Observability** | OpenTelemetry Tracing | Distributed tracing with OTLP export |
| | Prometheus Metrics | Built-in `/metrics` endpoint |
| | Structured Logging | JSON logs with required fields (trace_id, tenant_id, region) |
| **Health Checks** | Liveness Probe | `/healthz` - Kubernetes liveness check |
| | Readiness Probe | `/readyz` - Kubernetes readiness check with dependency status |
| **Security** | OPA Integration | Open Policy Agent middleware for policy-based authorization |
| | Security Headers | Response time, trace ID correlation headers |
| **Resilience** | Retry Pattern | Exponential backoff with configurable attempts |
| | Circuit Breaker | Failure threshold and recovery timeout |
| **Multi-tenancy** | Context Propagation | Tenant ID, region, and trace ID propagation end-to-end |
| **Testing** | Unit Tests | pytest with 80% coverage gate |
| **Deployment** | Docker | Multi-stage Dockerfile with security best practices |
| | Kubernetes | Complete manifests with HPA, PDB, NetworkPolicy |

## 📁 Project Structure

```
312826_architecture-security-poc/
├── src/
│   └── app/
│       ├── __init__.py
│       ├── main.py              # Application entry point
│       ├── config.py            # Pydantic settings
│       ├── context.py           # Request context management
│       ├── telemetry.py         # OpenTelemetry setup
│       ├── logging_config.py    # Structured logging
│       ├── middleware/
│       │   ├── __init__.py
│       │   ├── context.py       # Context extraction middleware
│       │   ├── logging.py       # Request/response logging
│       │   └── opa.py           # OPA policy enforcement
│       ├── routers/
│       │   ├── __init__.py
│       │   ├── health.py        # Health check endpoints
│       │   └── hello.py         # Example API endpoints
│       └── utils/
│           ├── __init__.py
│           ├── resilience.py    # Retry/circuit breaker patterns
│           └── http_client.py   # Resilient HTTP client
├── tests/
│   ├── conftest.py              # Test fixtures
│   ├── test_health.py
│   ├── test_hello.py
│   ├── test_context.py
│   ├── test_middleware.py
│   └── test_config.py
├── k8s/                         # Kubernetes manifests
│   ├── kustomization.yaml
│   ├── namespace.yaml
│   ├── configmap.yaml
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── ingress.yaml
│   ├── hpa.yaml
│   ├── pdb.yaml
│   ├── networkpolicy.yaml
│   └── servicemonitor.yaml
├── policies/
│   └── authz.rego               # Example OPA policy
├── Dockerfile
├── docker-compose.yaml
├── pyproject.toml
├── .env.example
├── .gitignore
├── .dockerignore
├── .pre-commit-config.yaml
└── README.md
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Docker (optional, for containerized deployment)
- kubectl (optional, for Kubernetes deployment)

### Local Development

1. **Clone and setup virtual environment:**
   ```bash
   cd 312826_architecture-security-poc
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   # source .venv/bin/activate  # Linux/macOS
   ```

2. **Install dependencies:**
   ```bash
   pip install -e ".[dev]"
   ```

3. **Configure environment:**
   ```bash
   copy .env.example .env
   # Edit .env as needed
   ```

4. **Run the application:**
   ```bash
   uvicorn app.main:app --reload
   ```

5. **Access the API:**
   - API: http://localhost:8000
   - Swagger UI: http://localhost:8000/docs
   - ReDoc: http://localhost:8000/redoc
   - Health: http://localhost:8000/healthz
   - Metrics: http://localhost:8000/metrics

### Docker Development

```bash
# Build and run
docker compose up --build

# With OPA sidecar
docker compose --profile with-opa up --build

# With full observability stack (Jaeger, OTel Collector)
docker compose --profile with-otel up --build
```

## 📊 API Endpoints

### Health & Observability

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/healthz` | GET | Liveness probe - returns 200 if running |
| `/readyz` | GET | Readiness probe - checks dependencies |
| `/metrics` | GET | Prometheus metrics |

### Business API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/hello` | GET | Hello world with query parameter |
| `/api/v1/hello` | POST | Hello with custom greeting |
| `/api/v1/context` | GET | Debug endpoint showing request context |

## ⚙️ Configuration

All configuration is via environment variables with `APP_` prefix:

### Core Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_SERVICE_NAME` | golden-fastapi-template | Service name for logs/traces |
| `APP_SERVICE_VERSION` | 1.0.0 | Service version |
| `APP_ENVIRONMENT` | local | Deployment environment |
| `APP_DEBUG` | false | Enable debug mode |
| `APP_LOG_LEVEL` | INFO | Logging level |
| `APP_HOST` | 0.0.0.0 | Server bind host |
| `APP_PORT` | 8000 | Server bind port |

### Multi-tenancy

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_DEFAULT_TENANT_ID` | default | Default tenant when not in header |
| `APP_DEFAULT_REGION` | us-east-1 | Default region |

### OpenTelemetry

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_ENABLE_TRACING` | true | Enable distributed tracing |
| `APP_ENABLE_METRICS` | true | Enable Prometheus metrics |
| `APP_OTLP_ENDPOINT` | (none) | OTLP exporter endpoint |
| `APP_OTLP_INSECURE` | true | Use insecure connection |

### OPA (Open Policy Agent)

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_OPA_ENABLED` | false | Enable OPA enforcement |
| `APP_OPA_URL` | http://localhost:8181 | OPA server URL |
| `APP_OPA_POLICY_PATH` | /v1/data/authz/allow | Policy endpoint path |
| `APP_OPA_TIMEOUT_SECONDS` | 1.0 | Request timeout |

### Resilience

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_RETRY_MAX_ATTEMPTS` | 3 | Max retry attempts |
| `APP_RETRY_BASE_DELAY_SECONDS` | 0.5 | Base delay between retries |
| `APP_CIRCUIT_BREAKER_FAILURE_THRESHOLD` | 5 | Failures before circuit opens |
| `APP_CIRCUIT_BREAKER_RECOVERY_TIMEOUT` | 30 | Seconds before recovery attempt |

## 🔍 Context Propagation

The template automatically propagates context through requests:

### Request Headers (Inbound)

| Header | Context Field | Description |
|--------|---------------|-------------|
| `X-Trace-ID` / `X-Request-ID` | trace_id | Distributed tracing correlation |
| `X-Run-ID` | run_id | Application execution ID |
| `X-Tenant-ID` | tenant_id | Multi-tenant identifier |
| `X-Region` | region | Geographic region |

### Response Headers (Outbound)

| Header | Description |
|--------|-------------|
| `X-Trace-ID` | Echo of request trace ID |
| `X-Run-ID` | Echo of request run ID (if provided) |
| `X-Response-Time-Ms` | Request processing duration |

### Log Format

All logs include these required fields:

```json
{
  "timestamp": "2024-01-15T10:30:00.000Z",
  "level": "info",
  "event": "request_completed",
  "service": "golden-fastapi-template",
  "version": "1.0.0",
  "environment": "prod",
  "trace_id": "abc123...",
  "tenant_id": "acme-corp",
  "region": "us-east-1",
  "method": "GET",
  "path": "/api/v1/hello",
  "status_code": 200,
  "duration_ms": 12.5
}
```

## 🛡️ Resilience Patterns

### Retry with Exponential Backoff

```python
from app.utils import with_retry

@with_retry(max_attempts=3, retry_on=(httpx.HTTPError,))
async def call_external_service():
    async with httpx.AsyncClient() as client:
        return await client.get("https://api.example.com/data")
```

### Circuit Breaker

```python
from app.utils import with_circuit_breaker

@with_circuit_breaker("payment_service", failure_threshold=5)
async def process_payment(amount: float):
    # If 5 failures occur, circuit opens and requests fail fast
    ...
```

### Combined Resilience

```python
from app.utils.resilience import with_resilience

@with_resilience("external_api", max_retry_attempts=3, failure_threshold=5)
async def call_api():
    # Retry first, then circuit breaker
    ...
```

### Pre-built Resilient HTTP Client

```python
from app.utils.http_client import ResilientClient

async with ResilientClient(base_url="https://api.example.com") as client:
    response = await client.get("/users")  # Automatic retry + circuit breaker
```

## 🔐 OPA Integration

The template includes middleware for Open Policy Agent integration:

1. **Enable OPA:**
   ```bash
   APP_OPA_ENABLED=true
   APP_OPA_URL=http://opa:8181
   ```

2. **Define policies** in `policies/authz.rego`:
   ```rego
   package authz

   default allow := false

   allow if {
       input.context.tenant_id != ""
       startswith(input.request.path, "/api/")
   }
   ```

3. **Input document sent to OPA:**
   ```json
   {
     "input": {
       "request": {
         "method": "GET",
         "path": "/api/v1/hello",
         "headers": {...}
       },
       "context": {
         "trace_id": "...",
         "tenant_id": "acme-corp",
         "region": "us-east-1"
       },
       "auth": {
         "token": "..."
       }
     }
   }
   ```

## 🧪 Testing

### Run Tests

```bash
# Run all tests with coverage
pytest

# Run specific test file
pytest tests/test_hello.py

# Run with verbose output
pytest -v

# Generate HTML coverage report
pytest --cov-report=html
```

### Coverage Gate

Tests are configured with an 80% coverage requirement. This is enforced in `pyproject.toml`:

```toml
[tool.pytest.ini_options]
addopts = ["--cov-fail-under=80"]
```

## 🐳 Docker

### Build Image

```bash
# Production image
docker build -t golden-fastapi-template:latest .

# Development image with hot reload
docker build --target development -t golden-fastapi-template:dev .
```

### Run Container

```bash
docker run -p 8000:8000 \
  -e APP_ENVIRONMENT=prod \
  -e APP_LOG_LEVEL=INFO \
  golden-fastapi-template:latest
```

## ☸️ Kubernetes Deployment

### Deploy with Kustomize

```bash
# Preview manifests
kubectl kustomize k8s/

# Apply to cluster
kubectl apply -k k8s/

# Or apply individually
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
```

### Verify Deployment

```bash
kubectl -n golden-fastapi get pods
kubectl -n golden-fastapi get svc
kubectl -n golden-fastapi logs -l app.kubernetes.io/name=golden-fastapi-template
```

### Key Kubernetes Features

- **Security**: Non-root user, read-only filesystem, dropped capabilities
- **High Availability**: PodDisruptionBudget, anti-affinity rules
- **Auto-scaling**: HorizontalPodAutoscaler based on CPU/memory
- **Network Security**: NetworkPolicy for ingress/egress control
- **Observability**: ServiceMonitor for Prometheus scraping

## 🔧 Development Tools

### Pre-commit Hooks

```bash
# Install hooks
pre-commit install

# Run manually
pre-commit run --all-files
```

### Code Quality

```bash
# Lint with ruff
ruff check src tests

# Format code
ruff format src tests

# Type checking
mypy src
```

## 📚 Extending the Template

### Adding New Endpoints

1. Create a new router in `src/app/routers/`:
   ```python
   from fastapi import APIRouter
   router = APIRouter(prefix="/api/v1/users", tags=["Users"])
   
   @router.get("/")
   async def list_users():
       ...
   ```

2. Register in `src/app/main.py`:
   ```python
   from app.routers.users import router as users_router
   app.include_router(users_router)
   ```

### Adding Database Support

1. Add database dependency to `pyproject.toml`
2. Create connection pool in lifespan manager
3. Add health check in `/readyz`

### Adding Authentication

1. Create auth middleware or dependency
2. Integrate with OPA for authorization
3. Update OPA policy

---

**Built with ❤️ by the Reinvention AI SRE DevOps Team**