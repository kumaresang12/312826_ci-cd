# Application Onboarding Guide

This guide walks you through onboarding a new application to the RIAI CI/CD platform using the **build-once-deploy-many** model.

## Overview

The onboarding process requires changes in two places:

| Location | What to add |
|----------|-------------|
| **Application repository** | Kubernetes manifests, Dockerfile, build workflow |
| **312826_ci-cd repository** | Application config and environment definitions |

```
┌──────────────────────────────────────────┐     ┌──────────────────────────────────────┐
│          APPLICATION REPO                │     │           312826_ci-cd               │
│                                          │     │                                      │
│  .github/workflows/                      │     │  deployments/applications/<app>/     │
│      └── build-<app>.yml                 │     │      ├── config.yaml                 │
│                                          │     │      └── environments/               │
│  k8s/                                    │     │          ├── sandbox.yaml            │
│      ├── base/                           │     │          ├── development.yaml        │
│      │   ├── kustomization.yaml          │     │          ├── test.yaml               │
│      │   ├── deployment.yaml             │     │          ├── performance.yaml        │
│      │   └── ...                         │     │          └── production.yaml         │
│      └── overlays/                       │     │                                      │
│          ├── sandbox/                    │     └──────────────────────────────────────┘
│          ├── development/                │
│          └── production/                 │
│                                          │
│  deploy/                                 │
│      └── values.yaml                     │
│                                          │
│  Dockerfile                              │
└──────────────────────────────────────────┘
```

---

## Part 1: Application Repository Setup

### 1.1 Dockerfile

Create a production-ready Dockerfile at the repository root.

#### Python Application

```dockerfile
FROM python:3.13-slim

WORKDIR /app

# Install dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Create non-root user
RUN groupadd --gid 1000 appuser && \
    useradd --uid 1000 --gid appuser --shell /bin/bash --create-home appuser

# Copy application code
COPY src/ ./src/

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src

EXPOSE 8000

USER appuser

CMD ["uvicorn", "myapp.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### Node.js/pnpm Application

```dockerfile
# Build stage
FROM node:20-alpine AS builder

WORKDIR /app

RUN corepack enable && corepack prepare pnpm@9 --activate

COPY pnpm-lock.yaml package.json ./
RUN pnpm fetch

COPY . .
RUN pnpm install --offline && pnpm build

# Production stage
FROM nginx:alpine

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/nginx.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
```

---

### 1.2 Kubernetes Manifests (Kustomize)

Create the following structure in your repository:

```
k8s/
├── kustomization.yaml        # Root kustomization (points to base)
├── base/
│   ├── kustomization.yaml    # Base resources
│   ├── namespace.yaml
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── configmap.yaml
│   ├── secrets.yaml
│   ├── ingress.yaml
│   ├── hpa.yaml
│   ├── pdb.yaml
│   └── networkpolicy.yaml
└── overlays/
    ├── sandbox/
    │   ├── kustomization.yaml
    │   ├── deployment-patch.yaml
    │   └── hpa-patch.yaml
    ├── development/
    ├── test/
    ├── performance/
    └── production/
```

#### k8s/kustomization.yaml (root)

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - base
images:
  - name: my-app
    newName: my-app
    newTag: latest
```

#### k8s/base/kustomization.yaml

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: my-app

resources:
  - namespace.yaml
  - configmap.yaml
  - secrets.yaml
  - deployment.yaml
  - service.yaml
  - ingress.yaml
  - hpa.yaml
  - pdb.yaml
  - networkpolicy.yaml

labels:
  - pairs:
      app.kubernetes.io/name: my-app
      app.kubernetes.io/part-of: my-product
      app.kubernetes.io/managed-by: kustomize
    includeSelectors: false
    includeTemplates: true

images:
  - name: my-app
    newName: my-app
    newTag: latest
```

#### k8s/base/deployment.yaml

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: my-app
  template:
    metadata:
      labels:
        app.kubernetes.io/name: my-app
    spec:
        - name: api
          image: my-app:latest
          ports:
            - containerPort: 8000
          envFrom:
            - configMapRef:
                name: my-app-config
            - secretRef:
                name: my-app-secrets
          livenessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 30
          readinessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 5
            periodSeconds: 10
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

#### k8s/base/service.yaml

```yaml
apiVersion: v1
kind: Service
metadata:
  name: my-app
spec:
  selector:
    app.kubernetes.io/name: my-app
  ports:
    - port: 80
      targetPort: 8000
  type: ClusterIP
```

#### k8s/base/hpa.yaml

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: my-app
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  minReplicas: 1
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 80
```

#### k8s/base/pdb.yaml

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: my-app
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: my-app
```

#### k8s/base/networkpolicy.yaml

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: my-app
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: my-app
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: istio-system
      ports:
        - protocol: TCP
          port: 8000
  egress:
    - {}  # Allow all egress; tighten as needed
```

#### k8s/overlays/sandbox/kustomization.yaml

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: deployment-patch.yaml
  - path: hpa-patch.yaml
```

#### k8s/overlays/sandbox/deployment-patch.yaml

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
spec:
  replicas: 1
  template:
    spec:
      containers:
        - name: api
          resources:
            requests:
              cpu: "50m"
              memory: "128Mi"
            limits:
              cpu: "200m"
              memory: "256Mi"
```

#### k8s/overlays/sandbox/hpa-patch.yaml

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: my-app
spec:
  minReplicas: 1
  maxReplicas: 2
```

---

### 1.3 Deploy Values (Placeholder Configuration)

Create `deploy/values.yaml` to define SSM parameter mappings and local defaults.

```yaml
apiVersion: riai.accenture.com/v1
kind: PlaceholderValues
metadata:
  name: my-app

values:
  # ── From SSM Parameter Store ───────────────────────────────────────
  # Use the pattern: ssm:///${ENVIRONMENT}/riai/<service>/<parameter>
  KEYCLOAK_URL:        "ssm:///${ENVIRONMENT}/riai/keycloak/url"
  KEYCLOAK_REALM:      "ssm:///${ENVIRONMENT}/riai/keycloak/realm"
  KEYCLOAK_CLIENT_ID:  "ssm:///${ENVIRONMENT}/riai/my-app/keycloak/client_id"
  DATABASE_URL:        "ssm:///${ENVIRONMENT}/riai/my-app/database/url"
  API_KEY:             "ssm:///${ENVIRONMENT}/riai/my-app/api_key"

localDefaults:
  KEYCLOAK_URL: "http://localhost:8080"
  KEYCLOAK_REALM: "riai"
  KEYCLOAK_CLIENT_ID: "my-app-local"
  DATABASE_URL: "postgresql://localhost:5432/myapp"
  API_KEY: "local-dev-key"
```

---

### 1.4 Build Workflow

Create `.github/workflows/build-<app-name>.yml` in your repository.

#### Python Application

```yaml
name: My App — Build & Publish

on:
  push:
    branches: [main, dev]
    tags: ['v*']
    paths-ignore: ['**.md', 'docs/**']

  pull_request:
    branches: [main, dev]
    paths-ignore: ['**.md', 'docs/**']

  workflow_dispatch:
    inputs:
      version-override:
        description: 'Override version (leave empty for auto)'
        required: false
        type: string

  repository_dispatch:
    types: [build]

permissions:
  contents: read
  id-token: write

jobs:
  build:
    name: Build & Publish
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/py-build-publish.yml@dev
    with:
      # ═══════════════════════════════════════════════════════════════
      # REQUIRED - Update these for your application
      # ═══════════════════════════════════════════════════════════════
      app-name: my-app
      ecr-repository: reinvention-ai/my-app
      
      # ═══════════════════════════════════════════════════════════════
      # OPTIONAL - Customize as needed
      # ═══════════════════════════════════════════════════════════════
      working-directory: '.'
      python-version: '3.13'
      lint-paths: 'src tests'
      # skip-tests: false
      # deployment-type: kustomize
      # manifests-path: 'k8s/'
      # deploy-values-path: 'deploy/'
      # dockerfile: 'Dockerfile'
      
      # ═══════════════════════════════════════════════════════════════
      # PASS-THROUGH - Required for version detection
      # ═══════════════════════════════════════════════════════════════
      version-override: ${{ inputs.version-override || github.event.client_payload.version || '' }}
      caller-ref: ${{ github.event.client_payload.ref || github.ref }}
      caller-ref-name: ${{ github.event.client_payload.ref_name || github.ref_name }}
      caller-sha: ${{ github.event.client_payload.sha || github.sha }}
    secrets: inherit
```

#### Node.js/pnpm Application

```yaml
name: My UI App — Build & Publish

on:
  push:
    branches: [main, dev]
    tags: ['v*']
    paths-ignore: ['**.md', 'docs/**']

  pull_request:
    branches: [main, dev]
    paths-ignore: ['**.md', 'docs/**']

  workflow_dispatch:
    inputs:
      version-override:
        description: 'Override version (leave empty for auto)'
        required: false
        type: string

  repository_dispatch:
    types: [build]

permissions:
  contents: read
  id-token: write

jobs:
  build:
    name: Build & Publish
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/pnpm-build-publish.yml@dev
    with:
      # ═══════════════════════════════════════════════════════════════
      # REQUIRED - Update these for your application
      # ═══════════════════════════════════════════════════════════════
      app-name: my-ui-app
      ecr-repository: reinvention-ai/my-ui-app
      
      # ═══════════════════════════════════════════════════════════════
      # OPTIONAL - Customize as needed
      # ═══════════════════════════════════════════════════════════════
      working-directory: '.'
      node-version: '20'
      pnpm-version: '9'
      # skip-tests: false
      # skip-lint: false
      # skip-typecheck: false
      # deployment-type: kustomize
      # manifests-path: 'k8s/'
      # deploy-values-path: 'deploy/'
      # dockerfile: 'Dockerfile'
      # build-output-dir: 'dist'
      
      # ═══════════════════════════════════════════════════════════════
      # PASS-THROUGH - Required for version detection
      # ═══════════════════════════════════════════════════════════════
      version-override: ${{ inputs.version-override || github.event.client_payload.version || '' }}
      caller-ref: ${{ github.event.client_payload.ref || github.ref }}
      caller-ref-name: ${{ github.event.client_payload.ref_name || github.ref_name }}
      caller-sha: ${{ github.event.client_payload.sha || github.sha }}
    secrets: inherit
```

---

## Part 2: CI/CD Repository Setup

> **Process:**  
> 1. Create a feature branch in `312826_ci-cd` (e.g., `feat/RIAI-XXX-onboard-my-app`)
> 2. Add the files described below
> 3. Open a PR and request review from the **SRE team** (`@Accenture-NEU/riai-sre`)
> 4. SRE will validate the configuration and merge

### 2.1 Create Application Config

Create the application directory and config file:

**Path:** `deployments/applications/<app-name>/config.yaml`

```yaml
# Application Deployment Configuration
# =====================================
apiVersion: riai.accenture.com/v1
kind: ApplicationConfig

metadata:
  name: my-app                          # Must match directory name
  team: reinvention-ai                  # Team that owns this app
  description: My application description

# Default Kubernetes namespace
namespace: my-app

# Source repository information
source:
  repository: Accenture-NEU/312826_my-repo
  path: .                               # Working directory in repo
  buildWorkflow: build-my-app.yml       # Build workflow filename

# Docker image configuration
image:
  repository: reinvention-ai/my-app     # ECR repository path

# Deployment configuration
deployment:
  type: kustomize                       # kustomize | helm | raw
  manifestsPath: k8s/                   # Path in artifact to manifests
  deploymentName: my-app                # K8s Deployment name for rollout tracking

# Health check configuration
health:
  endpoint: /health
  port: 8000
  timeout: 30s

# Resource defaults (can be overridden per environment)
resources:
  requests:
    cpu: 100m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 512Mi

# Scaling defaults
scaling:
  minReplicas: 1
  maxReplicas: 5

# Allowed environments (optional - leave empty to allow all)
allowedEnvironments:
  - myappsbx01
  - myappdev01
  - myappprod01

# Dependencies (applications that must be deployed first)
dependencies: []
```

### 2.2 Create Environment Configurations

Create environment-specific configuration files:

**Path:** `deployments/applications/<app-name>/environments/`

#### sandbox.yaml

```yaml
# Sandbox Environment Configuration
env:
  ENVIRONMENT: dev
  LOG_LEVEL: DEBUG
  APP_DEBUG: "true"
```

#### development.yaml

```yaml
# Development Environment Configuration
env:
  ENVIRONMENT: dev
  LOG_LEVEL: DEBUG
  APP_DEBUG: "false"
```

#### test.yaml

```yaml
# Test Environment Configuration
env:
  ENVIRONMENT: staging
  LOG_LEVEL: DEBUG
  APP_DEBUG: "false"
```

#### performance.yaml

```yaml
# Performance Environment Configuration
env:
  ENVIRONMENT: staging
  LOG_LEVEL: INFO
  APP_DEBUG: "false"
```

#### production.yaml

```yaml
# Production Environment Configuration
env:
  ENVIRONMENT: prod
  LOG_LEVEL: WARN
  APP_DEBUG: "false"
```

### 2.3 Register Application in Deploy Workflows

Add your application to the dropdown options in the following workflow files in `312826_ci-cd/.github/workflows/`:

| Workflow | Purpose |
|----------|---------|
| `deploy-application.yml` | Manual deployment to any environment |
| `auto-deploy-from-app-build.yml` | Auto-deploy after successful builds |
| `build-and-deploy.yml` | Combined build + deploy workflow |
| `rollback.yml` | Emergency rollback |

In each workflow, find the `workflow_dispatch.inputs.application.options` array and add your application (keep alphabetical order):

```yaml
inputs:
  application:
    description: 'Application to deploy'
    required: true
    type: choice
    options:
      - canvas-backend
      - canvas-web
      - ump-api
      - my-app              # ← Add your application here
```

---

## Final Directory Structure

### Application Repository

```
my-repo/
├── .github/
│   └── workflows/
│       └── build-my-app.yml          # Build workflow
├── deploy/
│   └── values.yaml                   # SSM parameter mappings
├── k8s/
│   ├── kustomization.yaml
│   ├── base/
│   │   ├── kustomization.yaml
│   │   ├── namespace.yaml
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   ├── configmap.yaml
│   │   ├── secrets.yaml
│   │   ├── ingress.yaml
│   │   ├── hpa.yaml
│   │   ├── pdb.yaml
│   │   └── networkpolicy.yaml
│   └── overlays/
│       ├── sandbox/
│       │   ├── kustomization.yaml
│       │   ├── deployment-patch.yaml
│       │   └── hpa-patch.yaml
│       ├── development/
│       ├── test/
│       ├── performance/
│       └── production/
├── src/                              # Application source code
├── tests/                            # Test files
├── Dockerfile
├── requirements.txt                  # Python dependencies
│   (or package.json for Node.js)
└── README.md
```

### CI/CD Repository

```
312826_ci-cd/
└── deployments/
    └── applications/
        └── my-app/
            ├── config.yaml
            └── environments/
                ├── sandbox.yaml
                ├── development.yaml
                ├── test.yaml
                ├── performance.yaml
                └── production.yaml
```

---

## Checklist

### Application Repository

- [ ] Dockerfile created with non-root user
- [ ] `k8s/base/` contains all required manifests
- [ ] `k8s/overlays/` contains environment-specific patches
- [ ] `deploy/values.yaml` defines SSM parameter mappings
- [ ] Build workflow created in `.github/workflows/`
- [ ] Health endpoint implemented (`/health`)

### CI/CD Repository

- [ ] `config.yaml` created in `deployments/applications/<app>/`
- [ ] Environment configs created for all target environments
- [ ] Application added to deploy workflow dropdowns

---

## Related Documentation

- [Build-Once-Deploy-Many Strategy](./Build-Once-Deploy-Many-Strategy.md)
- [Application Migration Guide](./Application-Migration-Guide.md)
- [CI-CD Strategy](./CI-CD%20Strategy.md)
- [GitHub Environments Configuration](./GitHub-Environments-Configuration.md)
