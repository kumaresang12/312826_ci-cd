# Workflow Templates

This directory contains workflow templates that application repositories can copy and customize to integrate with the centralized CI/CD system.

## Available Templates

| Template | Language/Runtime | Description |
|----------|------------------|-------------|
| [build-only.yml](workflows/build-only.yml) | Python | Full template with all options documented |
| [build-minimal.yml](workflows/build-minimal.yml) | Python | Ultra-minimal (2 values to change) |
| [pnpm-build.yml](workflows/pnpm-build.yml) | Node.js/pnpm | UI applications template |

## Quick Start

### Python Applications

Copy `workflows/build-only.yml` to your repo as `.github/workflows/build.yml`:

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/py-build-publish.yml@main
    with:
      app-name: my-python-app
      ecr-repository: sre-devops/my-python-app
      caller-ref: ${{ github.ref }}
      caller-ref-name: ${{ github.ref_name }}
      caller-sha: ${{ github.sha }}
    secrets: inherit
```

### Node.js/pnpm UI Applications

Copy `workflows/pnpm-build.yml` to your repo as `.github/workflows/build.yml`:

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/pnpm-build-publish.yml@main
    with:
      app-name: my-ui-app
      ecr-repository: sre-devops/my-ui-app
      caller-ref: ${{ github.ref }}
      caller-ref-name: ${{ github.ref_name }}
      caller-sha: ${{ github.sha }}
    secrets: inherit
```

## Setup Requirements

1. No `AWS_BUILD_ROLE_ARN` repository variable is currently required by these templates; the reusable build workflows use their existing built-in AWS role configuration.
2. Register your app in `312826_ci-cd/deployments/applications/<app-name>/`

---

## Python Workflow Examples

### Basic Application (default settings)

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/py-build-publish.yml@main
    with:
      app-name: my-application
      ecr-repository: sre-devops/my-application
    secrets: inherit
```

### Monorepo with Subdirectory

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/py-build-publish.yml@main
    with:
      app-name: my-service
      ecr-repository: sre-devops/my-service
      working-directory: services/my-service
    secrets: inherit
```

### Helm-based Application

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/py-build-publish.yml@main
    with:
      app-name: my-helm-app
      ecr-repository: sre-devops/my-helm-app
      deployment-type: helm
      manifests-path: helm/my-helm-app/
    secrets: inherit
```

### Custom Test Command

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/py-build-publish.yml@main
    with:
      app-name: my-app
      ecr-repository: sre-devops/my-app
      test-command: 'make test'
      coverage-threshold: '90'
    secrets: inherit
```

---

## Node.js/pnpm Workflow Examples

### Basic React/Vue/Next.js App

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/pnpm-build-publish.yml@main
    with:
      app-name: my-frontend
      ecr-repository: sre-devops/my-frontend
      node-version: '20'
    secrets: inherit
```

### With Custom Build Environment Variables

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/pnpm-build-publish.yml@main
    with:
      app-name: my-frontend
      ecr-repository: sre-devops/my-frontend
      build-env: |
        VITE_API_URL=/api
        VITE_FEATURE_FLAGS=true
    secrets: inherit
```

### Skip Type Checking (JavaScript project)

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/pnpm-build-publish.yml@main
    with:
      app-name: my-js-app
      ecr-repository: sre-devops/my-js-app
      skip-typecheck: true
    secrets: inherit
```

### Monorepo UI Package

```yaml
jobs:
  build:
    uses: Accenture-NEU/312826_ci-cd/.github/workflows/pnpm-build-publish.yml@main
    with:
      app-name: admin-dashboard
      ecr-repository: sre-devops/admin-dashboard
      working-directory: packages/admin-dashboard
    secrets: inherit
```

---

## Input Reference

### Python Workflow Inputs

| Input | Required | Default | Description |
|-------|----------|---------|-------------|
| `app-name` | ✅ | - | Application name |
| `ecr-repository` | ✅ | - | ECR repository path |
| `working-directory` | | `.` | App source directory |
| `python-version` | | `3.11` | Python version |
| `skip-tests` | | `false` | Skip test phase |
| `install-method` | | `auto` | `auto`, `requirements`, `editable`, `pep517` |
| `requirements-file` | | `requirements.txt` | Requirements file path |
| `lint-paths` | | `src app tests` | Paths to lint |
| `coverage-threshold` | | `0` | Min coverage (0 = disabled) |
| `test-command` | | - | Custom test command |
| `dockerfile` | | `Dockerfile` | Dockerfile path |
| `docker-context` | | `.` | Docker build context |
| `docker-target` | | - | Docker build target |
| `docker-build-args` | | - | Build args (KEY=VALUE per line) |
| `deployment-type` | | `kustomize` | `kustomize`, `helm`, `raw` |
| `manifests-path` | | `k8s/` | K8s manifests path |
| `publish-branches` | | `main,dev` | Branches to publish |

### Node.js/pnpm Workflow Inputs

| Input | Required | Default | Description |
|-------|----------|---------|-------------|
| `app-name` | ✅ | - | Application name |
| `ecr-repository` | ✅ | - | ECR repository path |
| `working-directory` | | `.` | App source directory |
| `node-version` | | `20` | Node.js version |
| `pnpm-version` | | `9` | pnpm version |
| `skip-tests` | | `false` | Skip all test phases |
| `skip-lint` | | `false` | Skip linting |
| `skip-typecheck` | | `false` | Skip TypeScript check |
| `lint-command` | | - | Custom lint command |
| `typecheck-command` | | - | Custom typecheck command |
| `test-command` | | - | Custom test command |
| `build-command` | | - | Custom build command |
| `coverage-threshold` | | `0` | Min coverage (0 = disabled) |
| `build-output-dir` | | `dist` | Build output directory |
| `build-env` | | - | Build env vars (KEY=VALUE per line) |
| `dockerfile` | | `Dockerfile` | Dockerfile path |
| `docker-context` | | `.` | Docker build context |
| `docker-target` | | - | Docker build target |
| `docker-build-args` | | - | Build args (KEY=VALUE per line) |
| `deployment-type` | | `kustomize` | `kustomize`, `helm`, `raw` |
| `manifests-path` | | `k8s/` | K8s manifests path |
| `publish-branches` | | `main,dev` | Branches to publish |

---

## Outputs

Both workflows provide these outputs for chaining:

| Output | Description |
|--------|-------------|
| `version` | The version that was built |
| `is-release` | Whether this is a release build (tag) |
| `image-digest` | Docker image digest |
| `image-uri` | Full Docker image URI |
| `artifacts-published` | Whether artifacts were published to S3 |

---

## After Build: Deployment

Once your build completes, artifacts are available in S3. To deploy:

1. **Promote** (if deploying to staging/production):
   - Go to `312826_ci-cd` → Actions → "Promote Artifact"
   - Select your app, version, source and target accounts

2. **Deploy**:
   - Go to `312826_ci-cd` → Actions → "Deploy Application"
   - Select your app, version, and target environment

See [Build-Once-Deploy-Many Strategy](../docs/Build-Once-Deploy-Many-Strategy.md) for details.
