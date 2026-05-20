# Application Migration Guide: Build-Once-Deploy-Many

## Overview

This guide describes how to migrate an application from the **legacy combined build+deploy model** (`py-k8s-build-deploy.yml`) to the **new separated build-once-deploy-many model** where:

- **Application repo** → builds, tests, pushes image to ECR, packages manifests, publishes artifacts to S3.
- **`312826_ci-cd` repo** → promotes images across accounts and deploys to any environment.

### Key Benefits

- Build once, deploy the same immutable artifact to sandbox → dev → test → perf → prod.
- Application teams own their build; platform team owns deployments.
- Environment configuration is centralized in `312826_ci-cd`, not scattered across SSM inline params.
- Placeholder substitution is declarative via `deploy/values.yaml`, not hardcoded in the workflow.

### Reference Implementations

- **Kustomize (Python):** `golden-fastapi-template` in `312826_architecture_blueprints/python-fastapi/` — canonical example for Kustomize-based Python apps.
- **Helm (Python):** `security-agent` in `312826_mkp-security-agent/` — canonical example for Helm-based Python apps.

---

## Architecture: Old vs New

### Old Model (py-k8s-build-deploy.yml / py-helm-build-deploy.yml)

```
Application Repo Workflow (Kustomize)         Application Repo Workflow (Helm)
├── Test & Lint                                ├── Test & Lint
├── Build Docker image → push to ECR           ├── Build Docker image → push to ECR
├── Fetch SSM parameters (inline)              ├── Fetch SSM parameters (inline)
├── envsubst on manifests                      ├── Build --set-string overrides from SSM
├── kustomize build                            ├── Merge secrets JSON into override values
└── kubectl apply to target EKS                └── helm upgrade --install to target EKS
```

- Environment selection is an input to the calling workflow.
- SSM parameters are listed inline in the workflow file (`ssm-parameters: |`).
- For Helm apps, GitHub Secrets are passed via `values_secrets` JSON and merged into Helm `--set-string` overrides.
- Build + deploy happen in a single workflow run.
- Each environment requires re-building or re-running the full workflow.

### New Model (py-build-publish.yml + deploy-application.yml)

```
Application Repo                          312826_ci-cd Repo
┌──────────────────────┐                  ┌──────────────────────────────┐
│ build workflow        │                  │ deploy-application.yml       │
│  ├── Determine version│                  │  ├── Promote artifact (ECR)  │
│  ├── Test & Lint      │                  │  ├── Prepare deployment      │
│  ├── Build & Push     │─── image ──────>│  │   ├── Load app config.yaml│
│  │   (DEV account ECR)│                  │  │   ├── Load env config     │
│  ├── Package artifacts│                  │  │   └── Download S3 artifact│
│  │   ├── k8s-manifests│─── S3 ────────>│  ├── Resolve placeholders    │
│  │   │  OR helm-chart │                  │  │   (deploy-values.yaml)    │
│  │   ├── deploy-values│                  │  ├── Render manifests        │
│  │   └── manifest.json│                  │  │   Kustomize: kustomize +  │
│  └── Publish to S3    │                  │  │     envsubst → kubectl    │
└──────────────────────┘                  │  │   Helm: resolve values →  │
                                           │  │     helm upgrade --install│
                                           └──────────────────────────────┘
```

---

## Migration Steps

### Step 1: Register the Application in `312826_ci-cd`

Create the application configuration in the ci-cd repository.

#### 1.1 Create `config.yaml`

**Path:** `deployments/applications/<app-name>/config.yaml`

This file defines how the deploy workflow finds and deploys your application.

```yaml
# Application Deployment Configuration
apiVersion: riai.accenture.com/v1
kind: ApplicationConfig

metadata:
  name: <app-name>                      # Must match the directory name
  team: <team-name>                     # e.g., reinvention-ai, sre-devops
  description: <one-line description>

# Default Kubernetes namespace
namespace: <k8s-namespace>

# Source repository information
source:
  repository: Accenture-NEU/<repo-name>  # e.g., 312826_Canvas
  path: <working-directory>              # e.g., backend, web, or . (root)
  buildWorkflow: <build-workflow-file>   # e.g., build-canvas-backend.yml

# Docker image
image:
  repository: <ecr-namespace>/<app-name> # e.g., reinvention-ai/canvas-backend

# Deployment configuration
deployment:
  type: kustomize                        # kustomize | helm | raw
  manifestsPath: k8s/                    # Path in the S3 artifact (e.g., k8s/, helm/, helmcharts/<app>chart/)
  deploymentName: <k8s-deployment-name>  # For rollout status tracking
  # Helm-specific (only when type: helm)
  # helmReleaseName: <release-name>      # Helm release name (defaults to app-name)

# Health check
health:
  endpoint: <health-path>               # e.g., /healthz, /v1/health/, /health
  port: <port>                           # e.g., 8000, 80
  timeout: 30s

# Resource defaults
resources:
  requests:
    cpu: <cpu-request>                   # e.g., 100m, 1000m
    memory: <mem-request>                # e.g., 256Mi, 1Gi
  limits:
    cpu: <cpu-limit>
    memory: <mem-limit>

# Scaling defaults
scaling:
  minReplicas: <min>
  maxReplicas: <max>

# Dependencies (apps that must be deployed before this one)
dependencies: []                         # e.g., [integration-hub]
```

**Field mapping from old workflow:**

| Old workflow input | New config.yaml field |
|---|---|
| `ecr-repository` | `image.repository` |
| `k8s-namespace` | `namespace` |
| `k8s-deployment-name` | `deployment.deploymentName` |
| `use-kustomize: true` | `deployment.type: kustomize` |
| `k8s-manifests-path` | `deployment.manifestsPath` |
| `helm-release-name` | `deployment.helmReleaseName` |
| `helm-chart-path` | `deployment.manifestsPath` (for Helm: path to chart dir) |
| `helm-namespace` | `namespace` |

#### 1.2 Create Environment Configuration Files

**Path:** `deployments/applications/<app-name>/environments/<type>.yaml`

Create one file per environment type: `sandbox.yaml`, `development.yaml`, `test.yaml`, `performance.yaml`, `production.yaml`.

These provide **runtime variables** that the deploy workflow exports to `GITHUB_ENV` before placeholder substitution. They replace the hardcoded connection between environment names and behavior.

```yaml
# <Environment Type> Configuration
env:
  ENVIRONMENT: <app-env-value>     # Maps to your app's expected value (dev, staging, prod)
  LOG_LEVEL: <level>               # DEBUG, INFO, WARN
  APP_DEBUG: "<true|false>"        # Quote booleans as strings
```

**Standard mapping:**

| Environment type | ENVIRONMENT value | LOG_LEVEL | APP_DEBUG |
|---|---|---|---|
| sandbox | dev | DEBUG | "true" |
| development | dev | DEBUG | "false" |
| test | staging | DEBUG | "false" |
| performance | staging | INFO | "false" |
| production | prod | WARN | "false" |

**Add application-specific env vars** here if they differ per environment type (not per cluster). Values that differ per cluster should be in SSM.

#### 1.3 Update Application Lists in CI-CD Workflows

Add your application to the `application` input options in the following workflows within `312826_ci-cd`:

| Workflow | Path |
|---|---|
| auto-deploy-from-app-build | `.github/workflows/auto-deploy-from-app-build.yml` |
| build-and-deploy | `.github/workflows/build-and-deploy.yml` |
| rollback | `.github/workflows/rollback.yml` |
| deploy-application | `.github/workflows/deploy-application.yml` |

In each workflow, locate the `workflow_dispatch.inputs.application.options` array and add your application name to the list:

```yaml
inputs:
  application:
    description: 'Application to deploy'
    required: true
    type: choice
    options:
      - canvas-backend
      - canvas-web
      - <your-app-name>    # Add your application here
```

This ensures your application appears in the GitHub Actions UI dropdown when triggering deployments manually.

---

### Step 2: Create the Build Workflow in the Application Repo

Replace the old workflow that calls `py-k8s-build-deploy.yml` or `py-helm-build-deploy.yml` with a new one that calls the appropriate reusable workflow:

| Application Type | Reusable Workflow | Example Apps |
|---|---|---|
| Python (any deployment type) | `py-build-publish.yml` | canvas-backend, security-agent |
| Node.js with pnpm | `pnpm-build-publish.yml` | canvas-web |
| Node.js with npm | `npm-build-publish.yml` | marketplace-ui |

The `deployment-type` input (`kustomize` or `helm`) controls which packaging path is used.

> **⚠️ Path Relativity Warning:**
> 
> Path handling differs between pnpm and npm workflows:
> 
> | Workflow | `manifests-path` / `deploy-values-path` relative to |
> |---|---|
> | `pnpm-build-publish.yml` | `working-directory` |
> | `npm-build-publish.yml` | **Repository root** |
> | `py-build-publish.yml` | `working-directory` |
> 
> **Examples for pnpm (paths relative to working-directory):**
> 
> | Repo structure | working-directory | manifests-path | Resolves to |
> |---|---|---|---|
> | `source/`, `helmcharts/chart/` | `source` | `../helmcharts/chart/` | `helmcharts/chart/` |
> | `backend/`, `backend/k8s/` | `backend` | `k8s/` | `backend/k8s/` |
> | `helm/`, `deploy/` (at root) | `.` | `helm/` | `helm/` |
> 
> **Examples for npm (paths relative to repo root):**
> 
> | Repo structure | working-directory | manifests-path | Resolves to |
> |---|---|---|---|
> | `source/`, `helmcharts/chart/` | `source` | `helmcharts/chart/` | `helmcharts/chart/` |
> | `deploy/` at root | `source` | `deploy` | `deploy/` |
> 
> **Common mistake (pnpm):** Using `helm/` when `working-directory` is `source` — this resolves to `source/helm/` which doesn't exist. Use `../helm/` instead.

#### 2.1 Python Applications (Kustomize)

**Path:** `.github/workflows/build-<app-name>.yml`

```yaml
name: Build <App Name>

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
      app-name: <app-name>
      ecr-repository: <ecr-namespace>/<app-name>
      working-directory: '<working-dir>'       # e.g., 'backend' or '.'
      # python-version: '3.11'
      # skip-tests: false
      lint-paths: 'src tests'
      # deployment-type: kustomize
      # manifests-path: 'k8s/'                  # Relative to working-directory!
      # deploy-values-path: 'deploy/'           # Relative to working-directory!
      # dockerfile: 'Dockerfile'
      version-override: ${{ inputs.version-override || github.event.client_payload.version || '' }}
      caller-ref: ${{ github.event.client_payload.ref || github.ref }}
      caller-ref-name: ${{ github.event.client_payload.ref_name || github.ref_name }}
      caller-sha: ${{ github.event.client_payload.sha || github.sha }}
    secrets: inherit
```

#### 2.2 Node.js Applications

Node.js frontend applications use either `pnpm-build-publish.yml` or `npm-build-publish.yml` depending on the package manager. Choose the appropriate subsection below.

##### 2.2a Node.js/pnpm Applications (Kustomize)

**Use for:** pnpm-based apps with Kustomize manifests (e.g., `canvas-web`).

**Path:** `.github/workflows/build-<app-name>.yml`

```yaml
name: Build <App Name>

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
      app-name: <app-name>
      ecr-repository: <ecr-namespace>/<app-name>
      working-directory: '<working-dir>'        # e.g., '.' if monorepo root
      # node-version: '20'
      # pnpm-version: '9'
      # skip-tests: false
      # dockerfile: 'web/Dockerfile'            # If Dockerfile is not at working-dir root
      # docker-context: '.'                     # Build context relative to working-dir
      # docker-build-args: |
      #   VITE_BASE_PATH=/riai/canvas-web
      # deployment-type: kustomize
      # manifests-path: 'web/k8s/'              # Relative to working-directory!
      # deploy-values-path: 'web/deploy/'       # Relative to working-directory!
      version-override: ${{ inputs.version-override || github.event.client_payload.version || '' }}
      caller-ref: ${{ github.event.client_payload.ref || github.ref }}
      caller-ref-name: ${{ github.event.client_payload.ref_name || github.ref_name }}
      caller-sha: ${{ github.event.client_payload.sha || github.sha }}
    secrets: inherit
```

##### 2.2b Node.js/npm Applications (Helm)

**Use for:** npm-based apps with Helm charts (e.g., `marketplace-ui`).

> **Note:** For apps that use npm (not pnpm) and have existing Helm charts, use `npm-build-publish.yml`. The key differences from pnpm are:
> - Uses `npm ci` instead of `pnpm install`
> - Uses `lockfile-path` instead of `pnpm-version`
> - Paths are relative to **repo root** (not `working-directory`) for `manifests-path` and `deploy-values-path`

**Path:** `.github/workflows/build-<app-name>.yml`

```yaml
name: Build <App Name>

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
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/npm-build-publish.yml@dev
    with:
      app-name: <app-name>
      ecr-repository: <ecr-namespace>/<app-name>
      working-directory: '<working-dir>'        # e.g., 'source' for marketplace-ui
      node-version: '20'
      lockfile-path: '<working-dir>/package-lock.json'  # Path to lockfile
      # skip-tests: true
      # skip-lint: true
      # skip-typecheck: true
      # build-output-path: 'dist'               # Where webpack/vite outputs
      dockerfile: '<path-to-Dockerfile>'        # e.g., 'servebuild/Dockerfile'
      docker-context: '<docker-context>'        # e.g., 'servebuild'
      deployment-type: helm                     # <── KEY: package as Helm chart
      manifests-path: '<chart-path>'            # e.g., 'helmcharts/neumpuichart' (relative to repo root!)
      deploy-values-path: 'deploy'              # Path to deploy/values.yaml (relative to repo root!)
      version-override: ${{ inputs.version-override || github.event.client_payload.version || '' }}
      caller-ref: ${{ github.event.client_payload.ref || github.ref }}
      caller-ref-name: ${{ github.event.client_payload.ref_name || github.ref_name }}
      caller-sha: ${{ github.event.client_payload.sha || github.sha }}
    secrets: inherit
```

**Example: marketplace-ui configuration:**
```yaml
working-directory: source
lockfile-path: source/package-lock.json
build-output-path: servebuild/build
dockerfile: servebuild/Dockerfile
docker-context: servebuild
deployment-type: helm
manifests-path: helmcharts/neumpuichart
deploy-values-path: deploy
```

#### 2.3 Python Applications (Helm)

**Path:** `.github/workflows/build-<app-name>.yml`

For Helm-based Python apps, the key difference is setting `deployment-type: helm` and pointing `manifests-path` to the **existing** Helm chart directory.

> **Important:** Preserve existing chart locations. If your chart is at `helmcharts/myapp-chart/`, use that path — do not create a new `helm/` directory.

```yaml
name: Build <App Name>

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
      app-name: <app-name>
      ecr-repository: <ecr-namespace>/<app-name>
      working-directory: '.'                    # or subdirectory
      # python-version: '3.11'
      # skip-tests: false
      lint-paths: 'app tests'
      deployment-type: helm                     # <── KEY CHANGE: package as Helm chart
      manifests-path: '../helmcharts/myapp-chart/'  # <── Relative to working-directory!
      # deploy-values-path: '../deploy/'        # <── Relative to working-directory!
      # dockerfile: 'Dockerfile'
      version-override: ${{ inputs.version-override || github.event.client_payload.version || '' }}
      caller-ref: ${{ github.event.client_payload.ref || github.ref }}
      caller-ref-name: ${{ github.event.client_payload.ref_name || github.ref_name }}
      caller-sha: ${{ github.event.client_payload.sha || github.sha }}
    secrets: inherit
```

**What the build workflow does differently for Helm:**
- Instead of `tar -czvf k8s-manifests.tar.gz`, it runs `helm package <chart-path>` → produces `helm-chart.tgz`.
- The `artifact-manifest.json` records `deployment.type: helm`.
- The deploy workflow (`deploy-application.yml`) detects this and runs the `deploy-helm` job instead of `deploy-kustomize`.

#### Key Differences from Old Workflow

| Aspect | Old (py-k8s-build-deploy / py-helm-build-deploy) | New (py/pnpm/npm-build-publish) |
|---|---|---|
| **Triggers** | `workflow_dispatch` only (manual) | `push`, `pull_request`, `workflow_dispatch`, `repository_dispatch` |
| **Environment input** | Required (selects target cluster) | Not needed (build is environment-agnostic) |
| **Deploy input** | Required (boolean) | Not applicable (deploy is separate) |
| **SSM parameters** | Inline in workflow file | Moved to `deploy/values.yaml` |
| **Secrets (Helm)** | `values_secrets` JSON in workflow | Moved to `deploy/values.yaml` with `secret://` source |
| **Image tag** | `github.sha` (hardcoded) | Auto-detected from git context (tags, branches, SHAs) |
| **Permissions** | `contents: write` | `contents: read` (build only needs read) |
| **Dry-run** | In build workflow | In deploy workflow only |
| **Output** | Image in target ECR | Image in DEV ECR + S3 artifact bundle |

---

### Step 3: Restructure Kubernetes Manifests / Helm Charts

Choose **one** of the two paths below based on your deployment type.

#### Path A: Kustomize Applications

The Kustomize approach requires a **base/overlays structure** so the deploy workflow can select the right overlay per environment type.

#### 3.1 Target Directory Structure

```
<app-dir>/k8s/
├── kustomization.yaml          # Root: references base, sets default image
├── README.md                   # Optional
├── base/
│   ├── kustomization.yaml      # Lists all base resources + common labels
│   ├── namespace.yaml
│   ├── configmap.yaml          # Uses ${PLACEHOLDER} syntax
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── ingress.yaml
│   ├── hpa.yaml                # Required by blueprint standards
│   ├── pdb.yaml                # Required by blueprint standards
│   └── networkpolicy.yaml      # Required by blueprint standards
└── overlays/
    ├── sandbox/
    │   ├── kustomization.yaml
    │   ├── deployment-patch.yaml
    │   └── hpa-patch.yaml
    ├── development/
    │   ├── kustomization.yaml
    │   ├── deployment-patch.yaml
    │   └── hpa-patch.yaml
    ├── test/
    │   ├── kustomization.yaml
    │   ├── deployment-patch.yaml
    │   └── hpa-patch.yaml
    ├── performance/
    │   ├── kustomization.yaml
    │   ├── deployment-patch.yaml
    │   ├── hpa-patch.yaml
    │   └── pdb-patch.yaml
    └── production/
        ├── kustomization.yaml
        ├── deployment-patch.yaml
        ├── hpa-patch.yaml
        └── pdb-patch.yaml
```

#### 3.2 Root kustomization.yaml

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - base
images:
  - name: <app-name>
    newName: <app-name>
    newTag: latest
```

The deploy workflow overrides the `images` section using `kustomize edit set image`.

#### 3.3 Base kustomization.yaml

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: <k8s-namespace>
resources:
  - namespace.yaml
  - configmap.yaml
  - deployment.yaml
  - service.yaml
  - hpa.yaml
  - pdb.yaml
  - networkpolicy.yaml
  - ingress.yaml
labels:
  - pairs:
      app.kubernetes.io/name: <app-name>
      app.kubernetes.io/part-of: platform
      app.kubernetes.io/managed-by: kustomize
    includeSelectors: true
images:
  - name: <app-name>
    newName: <app-name>
    newTag: latest
```

#### 3.4 Converting from Flat Manifests

If the application currently has a flat `k8s/` directory (no base/overlays), the migration involves:

1. **Create the directory structure** (`base/`, `overlays/`, `kustomization.yaml` files).
2. **Move existing manifests into `base/`**.
3. **Separate the ServiceAccount** from `deployment.yaml` into its own file, or keep it in the same file (both work).
4. **Add missing resources** required by the blueprint: `hpa.yaml`, `pdb.yaml`, `networkpolicy.yaml`.
5. **Create overlay patches** for each environment type with resource/scaling overrides.
6. **Convert Secret manifests to ConfigMap where possible.** Sensitive values should use `${PLACEHOLDER}` syntax and be sourced via `deploy/values.yaml` from SSM or GitHub Secrets.

#### 3.5 ConfigMap Placeholder Syntax

Replace hardcoded values and SSM-substituted values with `${PLACEHOLDER}` syntax:

```yaml
# Before (old approach - values injected by workflow envsubst from SSM)
data:
  KEYCLOAK_URL: "${KEYCLOAK_URL}"

# After (same syntax - but resolution is now declared in deploy/values.yaml)
data:
  KEYCLOAK_URL: "${KEYCLOAK_URL}"
```

The YAML syntax stays the same. What changes is **where the resolution is declared** — from inline `ssm-parameters` in the workflow to the `deploy/values.yaml` registry.

#### 3.6 Handling Secrets in Manifests

The old approach often used a separate `secret.yaml` with `${PLACEHOLDER}` values. The new approach supports this — `envsubst` runs on ALL rendered manifests. However, consider:

- **ConfigMap** for non-sensitive placeholders (URLs, flags, names).
- **Secret** for sensitive placeholders (passwords, API keys, tokens).
- Both use the same `${PLACEHOLDER}` syntax; the source type in `deploy/values.yaml` determines masking.

#### 3.7 Image Reference in deployment.yaml

The deploy workflow resolves images using `kustomize edit set image`. Ensure the image name in `deployment.yaml` matches what's in `kustomization.yaml`:

```yaml
# deployment.yaml
containers:
  - name: api
    image: <app-name>:latest   # This name must match the kustomization images[].name
```

The deploy workflow runs:
```bash
kustomize edit set image <app-name>=${ECR_URI}/<ecr-repo>:<version>
```

#### 3.8 Overlay kustomization.yaml Pattern

Each overlay follows this pattern:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: deployment-patch.yaml
  - path: hpa-patch.yaml
  # Add pdb-patch.yaml for performance and production overlays
```

Overlay patches are **strategic merge patches** that override specific fields:

```yaml
# deployment-patch.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: <app-name>
  namespace: <k8s-namespace>
spec:
  replicas: <env-specific-replicas>
  template:
    spec:
      containers:
        - name: <container-name>
          resources:
            requests:
              cpu: <value>
              memory: <value>
            limits:
              cpu: <value>
              memory: <value>
```

#### Path B: Helm Applications

For Helm-based applications, the chart structure stays standard. The deploy workflow packages the chart as a `.tgz`, then at deploy time resolves placeholders from `deploy/values.yaml` and passes them as a merged Helm values file.

##### 3B.1 Helm Chart Location

**Preserve existing chart locations.** If your application already has a Helm chart (e.g., at `helmcharts/<chart-name>/`), keep it there. The `manifests-path` input in the build workflow should point to the existing chart directory.

Common existing patterns:
- `helmcharts/<app>chart/` — e.g., `helmcharts/mcpscmchart/`
- `helm/<app>/`
- `charts/<app>/`
- `deploy/helm/`

**Only create a new directory** if the application doesn't have a Helm chart yet. In that case, use a consistent naming convention:

```
<app-dir>/helmcharts/<app>chart/
├── Chart.yaml                  # Chart metadata (name, version, appVersion)
├── values.yaml                 # Default values (static, non-sensitive)
├── <app>-values.yaml           # Optional: static overrides (custom values file)
└── templates/
    ├── _helpers.tpl             # Helm template helpers
    ├── deployment.yaml          # Deployment template
    ├── service.yaml             # Service template
    ├── configmap.yaml           # ConfigMap template
    ├── secret.yaml              # Secret template (conditional)
    ├── ingress.yaml             # Ingress template (if needed)
    ├── hpa.yaml                 # HPA template (recommended)
    ├── pdb.yaml                 # PDB template (recommended)
    └── networkpolicy.yaml       # NetworkPolicy template (recommended)
```

##### 3B.2 How the Deploy Workflow Handles Helm

The deploy workflow (`deploy-application.yml`) for Helm apps:

1. Downloads `helm-chart.tgz` and `deploy-values.yaml` from S3.
2. Loads environment config from `312826_ci-cd/deployments/applications/<app>/environments/<type>.yaml`.
3. Creates a `helm-values.yaml` override file with the image URI.
4. Resolves all placeholders from `deploy/values.yaml` (SSM, secrets, vars, env) into a merged values file.
5. Runs `helm upgrade --install <release> helm-chart.tgz --values helm-values.yaml`.

This means:
- **No `${PLACEHOLDER}` syntax in Helm templates.** Helm templates use standard `{{ .Values.xxx }}` syntax.
- **Dynamic values flow through `values.yaml` paths**, not envsubst.
- The `deploy/values.yaml` placeholder registry maps to flat keys that get injected as values overrides.

##### 3B.3 Chart values.yaml Design

Structure your `values.yaml` with clear sections for static config, dynamic config, and secrets:

```yaml
replicaCount: 1

image:
  repository: <ecr-namespace>/<app-name>
  tag: latest
  pullPolicy: Always

service:
  type: ClusterIP
  port: 8000

# Static environment variables (hardcoded, same across all environments)
env:
  HOST: "0.0.0.0"
  PORT: "8000"
  # Add app-specific static config here

# Dynamic configuration (populated by CI/CD from SSM, GitHub vars, etc.)
global:
  config: {}    # Non-sensitive values → rendered into ConfigMap
  secrets: {}   # Sensitive values → rendered into K8s Secret

resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"

livenessProbe:
  enabled: true
  path: /healthz
  initialDelaySeconds: 30
  periodSeconds: 20

readinessProbe:
  enabled: true
  path: /healthz
  initialDelaySeconds: 15
  periodSeconds: 10
```

**Key principles:**
- `env` section: static, environment-independent values → always in ConfigMap.
- `global.config.*`: dynamic, resolved at deploy time from SSM/vars → ConfigMap.
- `global.secrets.*`: sensitive, resolved at deploy time from SSM/secrets → K8s Secret.
- Image is overridden by the deploy workflow via the values override file.

##### 3B.4 ConfigMap Template Pattern

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ include "<app>.fullname" . }}
data:
  {{- range $key, $value := .Values.env }}
  {{ $key }}: {{ $value | quote }}
  {{- end }}
  {{- range $key, $value := .Values.global.config }}
  {{- if not (kindIs "map" $value) }}
  {{ $key }}: {{ $value | quote }}
  {{- end }}
  {{- end }}
```

##### 3B.5 Secret Template Pattern

```yaml
{{- if .Values.global.secrets }}
apiVersion: v1
kind: Secret
metadata:
  name: {{ include "<app>.fullname" . }}-secrets
type: Opaque
stringData:
  {{- range $key, $value := .Values.global.secrets }}
  {{ $key }}: {{ $value | quote }}
  {{- end }}
{{- end }}
```

##### 3B.6 Migrating from Old Helm Workflow

The old `py-helm-build-deploy.yml` workflow injected values via:
- SSM parameters → mapped to `global.config.<KEY>` via `--set-string`.
- GitHub secrets → passed as `values_secrets` JSON with explicit Helm paths like `global.secrets.MYWD_IV`.
- Image → set at `image-values-path` (e.g., `global.securityagent.image`).

In the new approach:
- SSM parameters → declared in `deploy/values.yaml` with `ssm://` source; resolved and merged into a values override file.
- GitHub secrets → declared in `deploy/values.yaml` with `secret://` source; resolved the same way.
- Image → set automatically by the deploy workflow in the values override file.
- The custom static values file (e.g., `security-agent-values.yaml`) is packaged inside the chart and can be listed as a default.

**Migration mapping for SSM parameters:**

```
# OLD (inline in workflow file):
ssm-parameters: |
  KEYCLOAK_CLIENT_ID=/riai/marketplace/keycloak/backend_client_id
  KEYCLOAK_CLIENT_SECRET=/riai/marketplace/keycloak/backend_client_secret

# These were injected as global.config.KEYCLOAK_CLIENT_ID, etc.

# NEW (deploy/values.yaml):
values:
  KEYCLOAK_CLIENT_ID:     "ssm:///${ENVIRONMENT}/riai/marketplace/keycloak/backend_client_id"
  KEYCLOAK_CLIENT_SECRET: "ssm:///${ENVIRONMENT}/riai/marketplace/keycloak/backend_client_secret"
```

**Migration mapping for GitHub Secrets:**

```
# OLD (inline in workflow file):
secrets:
  values_secrets: |-
    {
      "global.secrets.MYWD_IV": "${{ secrets.MYWD_IV }}",
      "global.secrets.MYWD_KEY": "${{ secrets.MYWD_KEY }}"
    }

# NEW (deploy/values.yaml):
values:
  MYWD_IV:  "secret://MYWD_IV"
  MYWD_KEY: "secret://MYWD_KEY"
```

The deploy workflow resolves these and writes them into the Helm values override file under an `env:` key. In the current `deploy-application.yml` implementation, charts should consume these values from `.Values.env` as flat key-value pairs.

> **Note:** `global.config.*` and `global.secrets.*` are **not** populated automatically by the deploy workflow. If your chart still expects those structures, add an explicit values-mapping step in the chart/templates (for example, remapping from `.Values.env`) before iterating them in ConfigMap or Secret templates.

##### 3B.7 Environment-Specific Overrides for Helm

Unlike Kustomize overlays, Helm uses **values layering**. Environment-specific overrides are handled by:

1. The `environments/<type>.yaml` config in `312826_ci-cd` (exports env vars like `ENVIRONMENT`, `LOG_LEVEL`).
2. The deploy workflow's `Prepare Helm values` step, which creates an override file with the image URI and merges environment config.
3. The `Resolve placeholders` step, which resolves `deploy/values.yaml` entries and adds them to the override file.

So you do **not** need overlay directories. All per-environment variation is handled through the values chain.

---

### Step 4: Create deploy/values.yaml (Placeholder Registry)

This file declares where each placeholder in your K8s manifests should be resolved from at deploy time.

**Path:** `<app-dir>/deploy/values.yaml`

```yaml
apiVersion: riai.accenture.com/v1
kind: PlaceholderValues
metadata:
  name: <app-name>

values:
  # ── From SSM Parameter Store ───────────────────────────────────────
  # Pattern: "ssm:///<path>" where ${ENVIRONMENT} is replaced with the
  # actual environment name (e.g., devops11, dev01, prod01)
  KEYCLOAK_URL: "ssm:///${ENVIRONMENT}/riai/keycloak/external_url"
  DB_HOST:      "ssm:///${ENVIRONMENT}/riai/aurora/cluster_endpoint"
  DB_PASSWORD:  "ssm:///${ENVIRONMENT}/riai/aurora/master_password"
  
  # ── From GitHub Secrets ────────────────────────────────────────────
  # Pattern: "secret://<SECRET_NAME>"
  API_SECRET_KEY: "secret://API_SECRET_KEY"
  
  # ── From GitHub Variables (with optional defaults) ─────────────────
  # Pattern: "var://<VAR_NAME>?default=<value>"
  LOG_LEVEL: "var://LOG_LEVEL?default=INFO"
  APP_DEBUG:  "var://APP_DEBUG?default=false"
  
  # ── From workflow environment ──────────────────────────────────────
  # Pattern: "env://<ENV_VAR_NAME>"
  # These come from the environment config files in 312826_ci-cd
  ENVIRONMENT: "env://ENVIRONMENT"

# Optional: suggested values for local development
localDefaults:
  KEYCLOAK_URL: "http://localhost:8080/realms/dev"
  DB_HOST: "localhost"
  DB_PASSWORD: "devpassword"
  LOG_LEVEL: "DEBUG"
  APP_DEBUG: "true"
  ENVIRONMENT: "local"
```

#### Source Types

| Source prefix | Resolved from | Example | Masked in logs |
|---|---|---|---|
| `ssm://` | AWS SSM Parameter Store | `ssm:///${ENVIRONMENT}/riai/aurora/cluster_endpoint` | Yes |
| `secret://` | GitHub Secrets (repo or environment) | `secret://API_SECRET_KEY` | Yes |
| `var://` | GitHub Variables (repo or environment) | `var://LOG_LEVEL?default=INFO` | No |
| `env://` | Workflow environment variables (set by env config) | `env://ENVIRONMENT` | No |

#### Mapping from Old SSM Parameters (Kustomize apps)

Convert each line from the old `ssm-parameters` input:

```
# OLD (inline in workflow file):
ssm-parameters: |
  KEYCLOAK_URL=/riai/canvas/keycloak/url
  DB_HOST=/riai/aurora/cluster_endpoint
  DB_PASSWORD=/riai/aurora/master_password

# NEW (deploy/values.yaml):
values:
  KEYCLOAK_URL: "ssm:///${ENVIRONMENT}/riai/canvas/keycloak/url"
  DB_HOST:      "ssm:///${ENVIRONMENT}/riai/aurora/cluster_endpoint"
  DB_PASSWORD:  "ssm:///${ENVIRONMENT}/riai/aurora/master_password"
```

> **Note:** The old workflow prepended `/{environment}` to each path automatically. In the new approach, include `${ENVIRONMENT}` explicitly in the SSM path. The deploy workflow replaces `${ENVIRONMENT}` with the actual environment name (e.g., `devops11`).

#### Mapping from Old Helm Workflow (Helm apps)

Convert SSM parameters **and** `values_secrets` JSON from the old `py-helm-build-deploy.yml` caller:

```
# OLD (inline ssm-parameters):
ssm-parameters: |
  KEYCLOAK_CLIENT_ID=/riai/marketplace/keycloak/backend_client_id
  KEYCLOAK_BASE_URL=/riai/keycloak/external_url

# OLD (inline secrets in workflow):
secrets:
  values_secrets: |-
    {
      "global.secrets.MYWD_IV": "${{ secrets.MYWD_IV }}",
      "global.secrets.AZURE_API_KEY": "${{ secrets.AZURE_API_KEY }}"
    }

# NEW (deploy/values.yaml — unified):
values:
  KEYCLOAK_CLIENT_ID: "ssm:///${ENVIRONMENT}/riai/marketplace/keycloak/backend_client_id"
  KEYCLOAK_BASE_URL:  "ssm:///${ENVIRONMENT}/riai/keycloak/external_url"
  MYWD_IV:            "secret://MYWD_IV"
  AZURE_API_KEY:      "secret://AZURE_API_KEY"
```

The deploy workflow resolves all entries regardless of source type and merges them into the Helm values override. The Helm template paths (e.g., `global.config.KEYCLOAK_CLIENT_ID`) are determined by where the chart templates read from, not by the placeholder registry.

---

### Step 5: Add Missing Enterprise Resources

Per the Architecture Blueprints standards, ensure these resources exist.

- **Kustomize apps:** Add to `k8s/base/` as static YAML files.
- **Helm apps:** Add as templates in your chart's `templates/` directory (e.g., `helmcharts/<app>chart/templates/`, `helm/templates/`) using Helm value references for configurability.

#### 5.1 HPA (Horizontal Pod Autoscaler)

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: <app-name>
  namespace: <k8s-namespace>
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: <app-name>
  minReplicas: 1
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 80
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 80
```

#### 5.2 PDB (Pod Disruption Budget)

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: <app-name>
  namespace: <k8s-namespace>
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: <app-name>
```

#### 5.3 NetworkPolicy

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: <app-name>
  namespace: <k8s-namespace>
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: <app-name>
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-nginx
      ports:
        - protocol: TCP
          port: <app-port>
  egress:
    - {}  # Allow all egress (restrict per app needs)
```

---

## Pre-Migration Checklist

For each application, verify before starting:

- [ ] **ECR repository exists** in the DEV account (`952787156724`).
- [ ] **S3 bucket** `312826-riai-deployment-artifacts` is accessible.
- [ ] **GitHub Environments** are configured in the application repo with `AWS_ACCOUNT_ID`, `AWS_REGION`, `ENVIRONMENT_TYPE`.
- [ ] **IAM roles** exist: `github-actions-build` (app repo), `github-actions-s3-read/write` (master account).
- [ ] **SSM parameters** referenced in `deploy/values.yaml` exist in the target environments.
- [ ] **GitHub Secrets** referenced in `deploy/values.yaml` are configured in the repo or environments.
- [ ] **Working directory** is clear (monorepo path vs. root).
- [ ] **Deployment type** is clear: Kustomize (has `k8s/` with kustomization.yaml) or Helm (has a chart directory with `Chart.yaml`).
- [ ] **Helm chart** (if Helm): `Chart.yaml` exists and templates are valid (`helm template ./<chart-dir>` succeeds locally).

---

## Post-Migration Verification

1. **Build verification:**
   - Trigger the new build workflow on a branch.
   - Confirm the image appears in DEV account ECR with the auto-generated version tag.
   - Confirm the S3 artifact bundle exists at `s3://312826-riai-deployment-artifacts/applications/<app-name>/<version>/`.
   - Verify `artifact-manifest.json` and `deploy-values.yaml` are in the bundle.
   - For **Kustomize**: verify `k8s-manifests.tar.gz` is present.
   - For **Helm**: verify `helm-chart.tgz` is present.

2. **Deploy verification:**
   - Run `deploy-application.yml` in `312826_ci-cd` with `dry-run: true`.
   - For **Kustomize**: check rendered manifests for correct image URI, resolved placeholders, and overlay selection.
   - For **Helm**: check `helm upgrade --install ... --dry-run` output for correct values injection.
   - Deploy to sandbox environment first.
   - Verify pod health, ingress routing, and application functionality.

3. **Cleanup:**
   - Remove or archive the old combined workflow from the application repo.
   - Remove inline SSM parameter lists.
   - Remove the `values_secrets` JSON block from the old workflow (now in `deploy/values.yaml`).
   - Remove any `deploy: true/false` and `environment` inputs from the build workflow.

---

## Application-Specific Notes

### canvas-backend (312826_Canvas)

| Property | Value |
|---|---|
| Working directory | `backend` |
| Reusable workflow | `py-build-publish.yml` |
| ECR repository | `reinvention-ai/canvas-backend` |
| K8s namespace | `canvas` |
| Deployment name | `canvas-backend` |
| Health endpoint | `/healthz` |
| Port | 8000 |
| Dockerfile | `Dockerfile` (at `backend/Dockerfile`) |
| Docker context | `.` (relative to working-dir) |
| Install method | `editable` |
| Current tests | Skipped |
| SSM params count | ~33 |
| Has Secret manifest | Yes (`secret.yaml`) |
| Extra: Init container | Alembic migrations (currently commented) |
| Special: Monorepo | Backend is at `backend/`, web is at `web/` |

**Migration specifics:**
- Move `backend/k8s/` contents into `backend/k8s/base/`.
- Create `backend/k8s/overlays/` with per-environment patches.
- Create `backend/deploy/values.yaml` mapping all ~33 SSM params + secrets.
- The `secret.yaml` can remain as-is (envsubst handles it).
- Add `hpa.yaml`, `pdb.yaml`, `networkpolicy.yaml` to base.
- Rename `deployment.yml` → `deployment.yaml` (follow kebab-case.yaml convention, consistent `.yaml` extension).

### canvas-web (312826_Canvas)

| Property | Value |
|---|---|
| Working directory | `.` (monorepo root, Docker context needs root for pnpm workspace) |
| Reusable workflow | `pnpm-build-publish.yml` |
| ECR repository | `reinvention-ai/canvas-web` |
| K8s namespace | `canvas` |
| Deployment name | `canvas-web` |
| Health endpoint | `/health` |
| Port | 80 |
| Dockerfile | `web/Dockerfile` (relative to repo root) |
| Docker context | `.` (needs repo root for workspace deps) |
| Docker build args | `VITE_BASE_PATH=/riai/canvas-web` |
| Node version | 22 |
| pnpm version | 9 |
| SSM params count | ~6 (frontend config: Keycloak, URLs) |
| Special: config.js | Runtime config mounted as ConfigMap |
| Special: nginx | Runs as UID 101 (nginx alpine), not 1000 |

**Migration specifics:**
- Move `web/k8s/` contents into `web/k8s/base/`.
- Create `web/k8s/overlays/` with per-environment patches.
- Create `web/deploy/values.yaml` mapping the ~6 SSM params.
- The ConfigMap contains a `config.js` with runtime JS variables — this pattern works with envsubst.
- `manifests-path` should be `web/k8s/` (relative to working directory `.`).
- `deploy-values-path` should be `web/deploy/` (relative to working directory `.`).
- Canvas web shares the `canvas` namespace with canvas-backend — the namespace manifest should only be in ONE of them, or use `createNamespace: false`.
- Add `hpa.yaml`, `pdb.yaml`, `networkpolicy.yaml` to base.
- Lower resource limits reflect an nginx static SPA (50m CPU, 64Mi mem).

### integration-hub (312826_Integration-Hub)

| Property | Value |
|---|---|
| Working directory | `.` |
| Reusable workflow | `py-build-publish.yml` |
| ECR repository | `reinvention-ai/integration-hub` |
| K8s namespace | `integration-hub` |
| Deployment name | `integration-hub` |
| Health endpoint | `/health` (to be verified) |
| Port | 8000 |
| Dockerfile | `Dockerfile` (at repo root) |
| Docker context | `.` |
| Install method | `editable` or `requirements` (has both pyproject.toml and requirements.txt) |
| Current tests | Skipped |
| Python version | 3.13-slim in Docker, 3.11 in CI |
| SSM params count | ~20 |
| Has Secret manifest | Yes (`secret.yml`) |
| Special: Temporal | Requires temporal address/namespace config |
| Special: HPA | Currently commented out |
| Special: No probes | Liveness/readiness probes missing in deployment |

**Migration specifics:**
- Move `k8s/` contents into `k8s/base/`.
- Create `k8s/overlays/` with per-environment patches.
- Create `deploy/values.yaml` mapping all ~20 SSM params.
- File extensions are `.yml` — consider standardizing to `.yaml` for consistency but not required.
- Add `hpa.yaml`, `pdb.yaml`, `networkpolicy.yaml` to base.
- **Add health probes** to `deployment.yaml` (currently missing — critical gap).
- Uncomment and configure HPA.
- Higher resource requirements (1000m CPU, 1Gi mem requests) due to AI workload.

### security-agent (312826_mkp-security-agent)

| Property | Value |
|---|---|
| Working directory | `.` |
| Reusable workflow | `py-build-publish.yml` |
| Deployment type | **Helm** |
| ECR repository | Use the repository defined in `312826_ci-cd/deployments/applications/security-agent/config.yaml` |
| K8s namespace | `marketplace` |
| Helm release name | `security-agent` |
| Health endpoint | `/.well-known/agent.json` |
| Port | 8000 |
| Dockerfile | `Dockerfile` (at repo root) |
| Docker context | `.` |
| Python version | 3.11 |
| Current tests | Skipped |
| SSM params count | ~6 (Keycloak, App URL, MCP SCM URL) |
| GitHub secrets count | ~6 (MYWD_IV, MYWD_KEY, AZURE_API_KEY, AZURE_API_VERSION, AZURE_LLM_NAME, AZURE_LLM_URL) |
| Helm chart path | `helm/` |
| Custom values file | `helm/security-agent-values.yaml` (static overrides) |
| Image values path | `global.securityagent.image` |
| Chart templates | deployment, service, configmap, secret, _helpers.tpl |
| Old workflow | `py-helm-build-deploy.yml` (combined build+deploy) |

**Migration specifics:**
- Set `deployment-type: helm` and `manifests-path: helm/` in the new build workflow.
- Create `deploy/values.yaml` combining the 6 SSM params and 6 GitHub secrets into a unified placeholder registry.
- The static values in `security-agent-values.yaml` remain unchanged — they are packaged inside the chart.
- No Kustomize overlay structure needed — Helm handles env-specific overrides via values layering.
- Add missing templates: `ingress.yaml`, `hpa.yaml`, `pdb.yaml`, `networkpolicy.yaml` (currently absent).
- Consider removing `imagePullSecrets` for the old Azure CR (`genai-cred`) since ECR uses IAM-based auth.
- The `config.yaml` in `312826_ci-cd` should set `deployment.type: helm`.
- Review the ConfigMap/Secret split: ensure `KEYCLOAK_CLIENT_SECRET` goes to `global.secrets` (K8s Secret), not `global.config` (ConfigMap).

### marketplace-ui (312826_mkp-ui)

| Property | Value |
|---|---|
| Working directory | `source` |
| Reusable workflow | `npm-build-publish.yml` |
| Deployment type | **Helm** |
| ECR repository | `reinvention-ai/marketplace-ui` |
| K8s namespace | `marketplace` |
| Helm release name | `neumpui` |
| Health endpoint | `/health` |
| Port | 5001 |
| Dockerfile | `servebuild/Dockerfile` (relative to working-dir) |
| Docker context | `servebuild` |
| Node version | 20 |
| Package manager | npm (not pnpm) |
| Build output | `servebuild/build/` (webpack outputs here) |
| SSM params count | ~4 (HOST, KEYCLOAK_URL, KEYCLOAK_REALM, KEYCLOAK_CLIENT_ID) |
| GitHub secrets count | ~7 (MYWD_IV, MYWD_KEY, CDN_URL, KEYCLOAK_IP_ALIAS, AUTH_BASE_PATH, KEYCLOAK_AUDIENCE_CLIENT_ID, CORS_ORIGINS) |
| Helm chart path | `helmcharts/neumpuichart/` |
| Custom values file | `helmcharts/neumpuichart/neumpui-values.yaml` |
| Image values path | `global.marketplaceui.image` |
| Old workflow | `py-helm-build-deploy.yml` (combined build+deploy) |

**Migration specifics:**
- Uses `npm-build-publish.yml` (not pnpm) — paths are relative to **repo root**, not working-directory.
- Set `deployment-type: helm` and `manifests-path: helmcharts/neumpuichart` in the build workflow.
- Create `deploy/values.yaml` at repo root combining 4 SSM params and 7 GitHub secrets.
- The Dockerfile expects pre-built static files copied to `servebuild/build/` — use `build-output-path: servebuild/build`.
- All secrets go to `global.config.*` in this chart (not separate `global.secrets`).
- Static values in `neumpui-values.yaml` are packaged inside the chart.
- Existing chart templates: deployment, service, configmap, ingress, hpa, approot-ingress.
- The `config.yaml` in `312826_ci-cd` sets `deployment.type: helm`, `helmReleaseName: neumpui`.

---

## Quick Reference: File Locations Summary

| What | Where | Example |
|---|---|---|
| App config | `312826_ci-cd/deployments/applications/<app>/config.yaml` | `golden-fastapi-template/config.yaml` |
| Env configs | `312826_ci-cd/deployments/applications/<app>/environments/*.yaml` | `development.yaml`, `production.yaml` |
| Build workflow | `<app-repo>/.github/workflows/build-<app>.yml` | `build-canvas-backend.yml` |
| K8s manifests | `<app-repo>/<working-dir>/k8s/base/` | `backend/k8s/base/deployment.yaml` |
| K8s overlays | `<app-repo>/<working-dir>/k8s/overlays/<env-type>/` | `k8s/overlays/production/` |
| Deploy values | `<app-repo>/deploy/values.yaml` or `<app-repo>/<working-dir>/deploy/values.yaml` | `deploy/values.yaml`, `backend/deploy/values.yaml` |
| Helm chart | Varies by repo (preserve existing location) | `helm/`, `helmcharts/<app>chart/`, `charts/<app>/` |
| Deploy workflow | `312826_ci-cd/.github/workflows/deploy-application.yml` | (shared, handles both Kustomize and Helm) |
