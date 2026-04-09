# Branch-Environment-Versioning Strategy

This document defines the comprehensive branching, environment mapping, and Docker image versioning strategy for containerized applications deployed to Kubernetes.

> **📘 Related Documentation:**
> - [Build-Once-Deploy-Many Strategy](./Build-Once-Deploy-Many-Strategy.md) - Comprehensive guide for cross-account artifact management and centralized deployments

## Table of Contents

- [Overview](#overview)
- [Branching Strategy](#branching-strategy)
- [Environment Mapping](#environment-mapping)
  - [Infrastructure Configuration Types](#infrastructure-configuration-types)
- [Versioning and Tagging Strategy](#versioning-and-tagging-strategy)
- [Workflow Diagrams](#workflow-diagrams)
- [Artifacts Management](#artifacts-management)
- [GitHub Actions Implementation](#github-actions-implementation)
- [GitHub Environment Setup](#github-environment-setup)
- [Traceability Matrix](#traceability-matrix)
- [Best Practices](#best-practices)

---

## Overview

This strategy ensures:

1. **Clear branch-to-environment mapping** - Each branch type deploys to specific environments
2. **Immutable, traceable Docker images** - Every image can be traced back to its source commit
3. **Semantic versioning for releases** - Production releases follow semver
4. **Automated deployments** - GitHub Actions handle the entire CI/CD pipeline
5. **Rollback capability** - Any previous version can be redeployed

---

## Branching Strategy

We follow a modified GitFlow branching model optimized for continuous delivery:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          BRANCHING MODEL                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   main ─────────●─────────●─────────●────●─────────────────► Production     │
│                 ↑         ↑         ↑    ↑                                  │
│                 │         │         │    │                                  │
│   release/──────●─────────●─────────●──────────────────────► UAT, Perf.     │
│                 ↑         ↑         ↑    ↑                                  │
│                 │         │         │    │                                  │
│   dev  ────●────●────●────●────●────●────●────●────●───────► Development    │
│            │         ↑         ↑         ↑                                  │
│            │         │         │         │                                  │
│   feat/────│─●──●──●─┘         │         │                                  │
│            │                   │         │                                  │
│   bugfix/──────────●──●──●─────┘         │                                  │
│            │                             │                                  │
│   hotfix/────────────────────●──●──●─────┘                                  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Branch Types

| Branch | Pattern | Purpose | Lifetime | Deploys To |
|--------|---------|---------|----------|------------|
| `main` | `main` | Production-ready code | Permanent | `prod` |
| `dev` | `dev` | Integration branch for development | Permanent | `dev`, `demo` |
| `feat/*` | `feat/<ticket>-<description>` | Short-lived branches used for implementing new functionality | Temporary | `sandbox` |
| `bugfix/*` | `bugfix/<ticket>-<description>` | Bug fixes for dev | Temporary | `sandbox` |
| `hotfix/*` | `hotfix/<ticket>-<description>` | Production emergency fixes | Temporary | `test` → `prod` |
| `release/*` | `release/v<version>` | Release preparation | Temporary | `test`, `performance` → `prod` |

### Branch Naming Convention

```
<type>/<ticket-id>-<short-description>

Examples:
  feat/PROJ-123-user-authentication
  bugfix/PROJ-456-fix-login-timeout
  hotfix/PROJ-789-critical-security-patch
  release/v1.2.0
```

---

## Environment Mapping

### Environment Hierarchy

```mermaid
flowchart TB
    subgraph Production["🔒 Production Tier"]
        PROD[("prod01<br/>Production")]
    end
    
    subgraph Release["🔶 Staging Tier"]
        DEMO[("demo01, uat01, perf01<br/>Demo/UAT/Performance")]
    end
    
    subgraph Development["🔵 Development Tier"]
        DEV[("dev01<br/>Development")]
        TEST[("test01<br/>Integration Testing")]
    end
       
    subgraph Sandbox["⚪ Sandbox Tier"]
        DEVOPS11[("devops11<br/>Sandbox 1")]
        DEVOPS15[("devops15<br/>Sandbox 2")]
        DEVOPS16[("devops16<br/>Sandbox 3")]
    end
    
    PROD --> DEMO
    DEMO --> DEV
    DEV --> TEST
    TEST --> DEVOPS11
    TEST --> DEVOPS15
    TEST --> DEVOPS16
```

### Environment Configuration

| Environment | Purpose | Branch Source | Infra Type | Auto Deploy | Manual Deploy | Approval Required |
|-------------|---------|---------------|------------|-------------|---------------|-------------------|
| `prod01` | Production | `main` | `production` | ❌ | ✅ | ✅ (2 reviewers) |
| `demo01` | Demo | `dev`, `release/*` | `development` | ❌ | ✅ | ✅ (1 reviewer) |
| `uat01` | UAT | `dev`, `release/*` | `test` | ❌ | ✅ | ✅ (1 reviewer) |
| `perf01` | Performance Testing | `dev`, `release/*` | `performance` | ❌ | ✅ | ✅ (1 reviewer) |
| `dev01` | Development | `dev` | `development` | ✅ | ✅ | ❌ |
| `test01` | Integration Testing | `feat/*`, `bugfix/*` | `test` | ✅ (on PR) | ✅ | ❌ |
| `devops*` | Sandbox/Experimentation | Any | `sandbox` | ❌ | ✅ | ❌ |

> Environment names in this strategy are illustrative examples used to describe the deployment model. Exact environment names and their current status are maintained in [CI-CD Environments.md](./CI-CD%20Environments.md).

### Branch → Environment Deployment Matrix

```mermaid
flowchart LR
    subgraph Branches["📁 Branches"]
        MAIN["main"]
        DEV["dev"]
        FEAT["feat/*"]
        BUG["bugfix/*"]
        HOT["hotfix/*"]
        REL["release/*"]
    end
    
    subgraph Environments["🎯 Environments"]
        PROD_ENV["prod01"]
        UAT_ENV["uat01"]
        DEMO_ENV["demo01"]
        PERF_ENV["perf01"]
        DEV_ENV["dev01"]
        TEST_ENV["test01"]
        SANDBOX["devops* (sandbox)"]
    end
    
    MAIN -->|"manual + approval"| PROD_ENV
    REL -->|"manual"| DEMO_ENV
    REL -->|"manual"| PERF_ENV
    REL -->|"manual"| UAT_ENV
    DEV -->|"auto on merge"| DEV_ENV
    DEV -->|"daily"| DEV_ENV
    FEAT -->|"manual"| SANDBOX
    BUG -->|"manual"| SANDBOX
    FEAT -->|"auto on PR"| TEST_ENV
    BUG -->|"auto on PR"| TEST_ENV
    HOT -->|"manual + approval"| PROD_ENV
    HOT -->|"manual"| UAT_ENV
```

### Infrastructure Configuration Types

Infrastructure components (e.g., Kafka) are provisioned using one of five **configuration type profiles**. These profiles are defined as Terraform `tfvars` files under `312826_Infrastructure/aws/<service>/tfvars/`. A shared `base.tfvars` is always applied first to set common values (operator versions, storage class, service type, metrics). The type-specific file then overrides resource sizing, replication factors, and retention settings.

Each environment maps to exactly one type:

| Type | `tfvars` file | Environments | Characteristics |
|------|--------------|-------------|----------------|
| `sandbox` | `sandbox.tfvars` | `devops*` | Minimal — single broker, no replication, 24 h log retention, lowest cost |
| `development` | `development.tfvars` | `dev01` | Moderate — 2 brokers, replication factor 2, 72 h retention |
| `test` | `test.tfvars` | `test01`, `uat01` | Production-like HA — 3 brokers, RF 3, min ISR 2, 7 d retention |
| `performance` | `performance.tfvars` | `perf01` | High-throughput — 5 brokers, 12 partitions, 14 d retention |
| `production` | `production.tfvars` | `prod01` | Full HA — 3 brokers, RF 3, min ISR 2, full resource allocation |

#### Detailed Settings Comparison

The following values are sourced directly from `312826_Infrastructure/aws/kafka/tfvars/`:

| Setting | `sandbox` | `development` | `test` | `performance` | `production` |
|---------|-----------|--------------|--------|--------------|-------------|
| **Brokers** | 1 | 2 | 3 | 5 | 3 |
| **CPU request / limit** | 500m / 1000m | 1000m / 2000m | 2000m / 4000m | 4000m / 8000m | 4000m / 8000m |
| **Memory request / limit** | 2Gi / 4Gi | 4Gi / 8Gi | 8Gi / 16Gi | 16Gi / 32Gi | 16Gi / 32Gi |
| **Broker JVM heap** | 2048m | 3072m | 4096m | 8192m | 8192m |
| **Storage per broker** | 20Gi | 50Gi | 100Gi | 200Gi | 200Gi |
| **Log retention** | 24 h | 72 h | 168 h (7 d) | 336 h (14 d) | 168 h (7 d) |
| **Partitions** | 1 | 3 | 6 | 12 | 6 |
| **Replication factor** | 1 | 2 | 3 | 3 | 3 |
| **Min ISR** | 1 | 1 | 2 | 2 | 2 |
| **Wait for deployment** | `false` | `true` | `true` | `true` | `true` |

> `sandbox` environments use replication factor 1 (single broker). They are **not suitable for testing data durability or failover behaviour**. Do not promote workloads that depend on message persistence directly from a sandbox environment.

---

## Versioning and Tagging Strategy

### Docker Image Tagging Schema

Every Docker image receives multiple tags for different use cases:

| Tag Type | Format | Example | Purpose |
|----------|--------|---------|---------|
| **Commit SHA** | `sha-<7-char>` | `sha-a1b2c3d` | Immutable, traceable to exact commit |
| **Branch** | `<branch-name>` | `dev`, `feat-xyz` | Latest from branch (mutable) |
| **PR** | `pr-<number>` | `pr-42` | Pull request preview |
| **Semantic Version** | `v<major>.<minor>.<patch>` | `v1.2.3` | Release versions |
| **Latest** | `latest` | `latest` | Latest from `main` (production) |
| **Environment** | `<env>-latest` | `dev-latest` | Latest deployed to environment |

### Image Tag Flow Diagram

```mermaid
flowchart TD
    subgraph Build["🔨 Build Phase"]
        COMMIT["Git Commit"]
        BUILD["Docker Build"]
    end
    
    subgraph Tags["🏷️ Image Tags"]
        SHA["sha-a1b2c3d<br/>(immutable)"]
        BRANCH["branch-dev<br/>(mutable)"]
        PR["pr-42<br/>(mutable)"]
        SEMVER["v1.2.3<br/>(immutable)"]
        LATEST["latest<br/>(mutable)"]
    end
    
    subgraph Registry["📦 ECR Registry"]
        ECR["account.dkr.ecr.region.amazonaws.com/app"]
    end
    
    COMMIT --> BUILD
    BUILD --> SHA
    BUILD --> BRANCH
    BUILD --> PR
    BUILD --> SEMVER
    BUILD --> LATEST
    
    SHA --> ECR
    BRANCH --> ECR
    PR --> ECR
    SEMVER --> ECR
    LATEST --> ECR
```

### Semantic Versioning Rules

Production releases follow [Semantic Versioning 2.0.0](https://semver.org/):

```
v<MAJOR>.<MINOR>.<PATCH>[-<prerelease>][+<build>]

Examples:
  v1.0.0          # Initial stable release
  v1.1.0          # New features (backward compatible)
  v1.1.1          # Bug fixes
  v2.0.0          # Breaking changes
  v1.2.0-rc.1     # Release candidate
  v1.2.0-beta.1   # Beta version
```

| Version Component | Increment When |
|-------------------|----------------|
| **MAJOR** | Breaking API changes, incompatible updates |
| **MINOR** | New features, backward compatible |
| **PATCH** | Bug fixes, backward compatible |
| **Pre-release** | Alpha, beta, RC versions |

### Tag Lifecycle by Branch

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant GH as GitHub
    participant CI as GitHub Actions
    participant ECR as ECR Registry
    participant K8s as Kubernetes
    
    Note over Dev,K8s: Feature Branch Flow
    Dev->>GH: Push feat/PROJ-123
    GH->>CI: Manual Trigger build
    CI->>ECR: Push sha-abc123
    ECR->>K8s: Manual deploy to sandbox env
    Dev->>GH: Create PR feat/PROJ-123
    GH->>CI: Auto-build
    CI->>ECR: Push sha-abc123
    CI->>ECR: Push pr-42
    ECR->>K8s: Auto-deploy to test env
    
    Note over Dev,K8s: Merge to Dev Flow
    Dev->>GH: Merge PR to dev
    GH->>CI: Auto-build
    CI->>ECR: Push sha-def456
    CI->>ECR: Push branch-dev
    CI->>ECR: Push dev-latest
    ECR->>K8s: Auto-deploy to dev01
    
    Note over Dev,K8s: Release to Production Flow
    Dev->>GH: Create release v1.2.0
    GH->>CI: Auto release build
    CI->>ECR: Push sha-ghi789
    CI->>ECR: Push v1.2.0
    CI->>ECR: Push latest
    ECR->>K8s: Manual deploy to uat (with approval)
    ECR->>K8s: Manual deploy to prod (with approval)
```

---

## Workflow Diagrams

### Complete CI/CD Pipeline

```mermaid
flowchart TB
    subgraph Trigger["🎯 Triggers"]
        PUSH["Push to branch"]
        PR["Pull Request"]
        TAG["Release Tag"]
        MANUAL["Manual Dispatch"]
    end
    
    subgraph CI["🔧 CI Pipeline"]
        LINT["Lint & Format"]
        TEST["Unit Tests"]
        COVERAGE["Coverage Check"]
        SECURITY["Security Scan"]
        BUILD["Docker Build"]
        PUSH_ECR["Push to ECR"]
    end
    
    subgraph CD["🚀 CD Pipeline"]
        DETERMINE["Determine Environment"]
        APPROVAL{{"Approval Gate"}}
        DEPLOY["Deploy to K8s"]
        VERIFY["Verify Deployment"]
        NOTIFY["Notify Status"]
    end
    
    PUSH --> LINT
    PR --> LINT
    TAG --> LINT
    MANUAL --> LINT
    
    LINT --> TEST
    TEST --> COVERAGE
    COVERAGE --> SECURITY
    SECURITY --> BUILD
    BUILD --> PUSH_ECR
    
    PUSH_ECR --> DETERMINE
    DETERMINE --> APPROVAL
    APPROVAL -->|Approved| DEPLOY
    DEPLOY --> VERIFY
    VERIFY --> NOTIFY
```

### Hotfix Flow

```mermaid
flowchart TB
    subgraph Detection["🔍 Issue Detection"]
        INCIDENT["Production Incident"]
    end
    
    subgraph Development["💻 Development"]
        HOTFIX["Create hotfix/*"]
        FIX["Implement Fix"]
        TEST_HOTFIX["Test in uat"]
    end
    
    subgraph Deployment["🚀 Deployment"]
        MERGE_MAIN["Merge to main"]
        DEPLOY_PROD["Deploy to prod"]
        MERGE_DEV["Cherry-pick to dev"]
    end
    
    INCIDENT --> HOTFIX
    HOTFIX --> FIX
    FIX --> TEST_HOTFIX
    TEST_HOTFIX --> MERGE_MAIN
    MERGE_MAIN --> DEPLOY_PROD
    DEPLOY_PROD --> MERGE_DEV
```

---

## Artifacts Management

This section describes the separation of concerns between build and deployment pipelines, and how artifacts flow from source code to deployed environments.

### Build vs Deploy Pipeline Separation

The CI/CD strategy follows a clear separation of responsibilities:

| Aspect | Build Pipelines | Deploy Pipelines |
|--------|-----------------|------------------|
| **Location** | Application code repository | Infrastructure repository |
| **Responsibility** | Build and publish artifacts | Read artifacts and deploy to environments |
| **Trigger** | Code changes (push, PR, tag) | Manual dispatch, scheduled, or artifact updates |
| **Output** | Versioned artifacts in registry | Running workloads in target environment |

### Artifacts Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              ARTIFACTS MANAGEMENT FLOW                                  │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                         │
│  ┌──────────────────────────────────┐       ┌──────────────────────────────────┐        │
│  │     APPLICATION REPOSITORY       │       │    INFRASTRUCTURE REPOSITORY     │        │
│  │   (e.g., 312826_my-service)      │       │     (312826_Infrastructure)      │        │
│  ├──────────────────────────────────┤       ├──────────────────────────────────┤        │
│  │                                  │       │                                  │        │
│  │  src/                            │       │  environments/                   │        │
│  │  tests/                          │       │      └── dev01/                  │        │
│  │  Dockerfile                      │       │      └── prod01/                 │        │
│  │  .github/                        │       │  .github/                        │        │
│  │      └── workflows/              │       │      └── workflows/              │        │
│  │          └── build.yml ◄─────┐   │       │          └── deploy.yml ◄────┐   │        │
│  │                              │   │       │                              │   │        │
│  └──────────────────────────────┼───┘       └──────────────────────────────┼───┘        │
│                                 │                                          │            │
│                          BUILD PIPELINE                             DEPLOY PIPELINE     │
│                                 │                                          │            │
│                                 ▼                                          │            │
│  ┌──────────────────────────────────────────────────────────────────┐      │            │
│  │                                                                  │      │            │
│  │                     ARTIFACT REPOSITORY                          │      │            │
│  │                        (TBD - ECR/GAR)                           │      │            │
│  │                                                                  │      │            │
│  │   ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │      │            │
│  │   │  my-service:    │  │  my-service:    │  │  my-service:    │  │      │            │
│  │   │  sha-abc123     │  │  v1.2.0         │  │  latest         │  │      │            │
│  │   └─────────────────┘  └─────────────────┘  └─────────────────┘  │      │            │
│  │                                                                  │      │            │
│  └──────────────────────────────────────────────────────────────────┘      │            │
│                                         │                                  │            │
│                                         │ PULL IMAGE                       │            │
│                                         ▼                                  │            │
│  ┌──────────────────────────────────────────────────────────────────┐      │            │
│  │                            TARGET ENVIRONMENTS                   │      │            │
│  │                                                                  │      │            │
│  │ ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐   │      │            │
│  │ │   dev01    │  │    test01  │  │    demo01  │  │   prod01   │   │      │            │
│  │ │  (AWS EKS) │  │  (AWS EKS) │  │  (AWS EKS) │  │  (AWS EKS) │   │◄─────│            │
│  │ └────────────┘  └────────────┘  └────────────┘  └────────────┘   │                   │
│  │                                                                  │                   │
│  └──────────────────────────────────────────────────────────────────┘                   │
│                                                                                         │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Pipeline Responsibilities

#### Build Pipeline (Application Repository)

The build pipeline lives within each application's code repository and is responsible for:

1. **Code Quality Checks** - Linting, formatting, static analysis
2. **Testing** - Unit tests, integration tests, coverage
3. **Security Scanning** - Dependency vulnerabilities, container scanning
4. **Artifact Creation** - Build Docker images, compile binaries
5. **Artifact Publishing** - Push to artifact repository with proper tags

```yaml
# Example: .github/workflows/build.yml (in application repo)
on:
  push:
    branches: [main, dev, 'feat/*']
  pull_request:
    branches: [main, dev]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Build Docker image
        run: docker build -t $IMAGE_NAME:$TAG .
      
      - name: Push to Artifact Repository
        run: docker push $REGISTRY/$IMAGE_NAME:$TAG
```

#### Deploy Pipeline (Infrastructure Repository)

The deploy pipeline lives in the Infrastructure repository and is responsible for:

1. **Artifact Retrieval** - Pull specific version from artifact repository
2. **Environment Configuration** - Apply environment-specific settings
3. **Deployment Execution** - Deploy to target Kubernetes cluster
4. **Verification** - Health checks, smoke tests
5. **Rollback** - Revert to previous version if deployment fails

```yaml
# Example: .github/workflows/deploy.yml (in infrastructure repo)
on:
  workflow_dispatch:
    inputs:
      environment:
        description: 'Target environment'
        required: true
        type: choice
        options: [dev01, test01, demo01, uat01, perf01, prod01]
      image_tag:
        description: 'Image tag to deploy'
        required: true

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - name: Pull artifact from repository
        run: docker pull $REGISTRY/$IMAGE_NAME:${{ inputs.image_tag }}
      
      - name: Deploy to Kubernetes
        run: kubectl set image deployment/$APP $APP=$REGISTRY/$IMAGE_NAME:${{ inputs.image_tag }}
```

### Artifact Repository Options

> **Note:** The artifact repository solution is to be defined. The choice depends on which artifact types are needed (Docker images, Python packages, universal/generic files, etc.).

| Option | Supported Artifact Types | Pros | Cons |
|--------|--------------------------|------|------|
| **AWS ECR + S3** | Docker/OCI images + Universal packages | Native AWS integration, IAM-based auth, seamless EKS integration | Docker images only, AWS-specific |
| **AWS CodeArtifact** | npm, PyPI, Maven, NuGet, Swift, Cargo, Ruby | Native AWS integration, upstream repo proxying, fine-grained IAM | No Docker images, AWS-specific |
| **Azure Artifacts** | npm, NuGet, Maven, PyPI, Universal Packages, Cargo | Multi-format including universal packages, Azure DevOps integration | Best with Azure ecosystem |
| **GitHub Packages** | Docker/OCI, npm, Maven, NuGet, RubyGems | Integrated with GitHub Actions, free for public repos | Limited retention policies, no PyPI |
| **JFrog Artifactory** | Docker, npm, PyPI, Maven, NuGet, Go, Helm, Generic/Universal | Universal multi-format support, advanced features | Additional cost/complexity, self-managed or SaaS |
| **Sonatype Nexus** | Docker, npm, PyPI, Maven, NuGet, Go, Helm, Raw/Generic | Open-source option (OSS), universal format support | Self-managed, less polished UI |

#### Artifact Type Requirements (TBD)

| Artifact Type | Use Case | Candidate Repositories |
|---------------|----------|------------------------|
| Docker/OCI Images | Container deployments to K8s | ECR, GitHub Packages, Artifactory, Nexus |
| Python Packages (PyPI) | Internal Python libraries | CodeArtifact, Azure Artifacts, Artifactory, Nexus |
| npm Packages | Internal JS/TS libraries | CodeArtifact, Azure Artifacts, GitHub Packages, Artifactory, Nexus |
| Universal/Generic Files | Zip archives, binaries, k8s configs | Azure Artifacts, Artifactory, Nexus |
| Helm Charts | Kubernetes package management | ECR, Artifactory, Nexus |

---

## GitHub Environment Setup

Each application repository must configure GitHub Environments to enable secure AWS deployments via OIDC. This section provides step-by-step instructions for setting up environments, variables, and branch protection rules.

### Environment Configuration Overview

| Environment | AWS Account | Branch Restrictions | Approval Required |
|-------------|-------------|---------------------|-------------------|
| `prod01` | Production | `main`, `hotfix/*` | ✅ 2 reviewers |
| `uat01` | Staging | `main`, `release/*`, `hotfix/*` | ✅ 1 reviewer |
| `demo01` | Staging | `main`, `release/*`, `hotfix/*` | ✅ 1 reviewer |
| `perf01` | Staging | `main`, `release/*`, `hotfix/*` | ❌ |
| `dev01` | Engineering | `main`, `release/*`, `dev`, `feat/*`, `bugfix/*` | ❌ |
| `test01` | Engineering | `main`, `release/*`, `dev`, `feat/*`, `bugfix/*` | ❌ |
| `devops*` | Sandbox | All branches | ❌ |

### Step 1: Create Environments

1. Navigate to your repository → **Settings** → **Environments**
2. Click **New environment**
3. Create each environment listed above

### Step 2: Configure Environment Variables

For each environment, add the following variables:

| Variable | Description | Values by Environment |
|----------|-------------|----------------------|
| `AWS_ACCOUNT_ID` | AWS Account ID for this environment | See table below |
| `AWS_REGION` | AWS Region for deployment | `us-east-1` |

#### AWS Account IDs

| Environment | AWS Account ID |
|-------------|---------------|
| `prod01` | `405226342779` |
| `uat01` | `219024422597` |
| `demo01` | `219024422597` |
| `perf01` | `219024422597` |
| `dev01` | `952787156724` |
| `test01` | `952787156724` |
| `devops11` | `787673060237` |
| `devops*` | `787673060237` |

### Step 3: Configure Branch Protection (Deployment Branches)

Branch protection ensures only authorized branches can deploy to each environment:

1. Go to **Settings** → **Environments** → Select environment
2. Under **Deployment branches**, select **Selected branches**
3. Add the allowed branch patterns:

#### Production (`prod01`)
```
main
hotfix/*
```

#### Staging (`uat01`, `demo01`, `perf01`)
```
main
release/*
hotfix/*
```

#### Engineering (`dev01`)
```
main
release/*
dev
```

#### Engineering (`test01`)
```
main
release/*
dev
feat/*
bugfix/*
```

#### Sandbox (`devops*`)
- Select **All branches** (no restrictions)

### Step 4: Configure Approval Rules

For environments requiring approval:

1. Go to **Settings** → **Environments** → Select environment
2. Check **Required reviewers**
3. Add the required reviewers or teams

| Environment | Required Reviewers |
|-------------|-------------------|
| `prod01` | 2 reviewers (e.g., `@platform-team`, `@tech-leads`) |
| `uat01` | 1 reviewer |
| `demo01` | 1 reviewer |

### Step 5: Additional Protection Rules (Optional)

Consider enabling these additional protections for production:

- **Wait timer**: Add a delay before deployment (e.g., 5 minutes for `prod01`)
- **Prevent self-review**: Require approval from someone other than the PR author

### Workflow Usage Example

Once environments are configured, workflows can use them:

```yaml
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: ${{ inputs.environment }}  # e.g., 'prod01', 'dev01'
    
    steps:
      - name: Configure AWS Credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::${{ vars.AWS_ACCOUNT_ID }}:role/github-actions-deploy-eks
          aws-region: ${{ vars.AWS_REGION }}
      
      - name: Deploy
        run: |
          echo "Deploying to ${{ inputs.environment }}"
          # Your deployment commands here
```

The IAM role trust policy (configured via `312826_Infrastructure/aws/iam-bootstrap`) validates that:
1. The request comes from a repo matching `312826_*`
2. The environment name matches the account's allowed environments

GitHub Environment protection rules enforce that only allowed branches can trigger deployments to each environment.

---

## Traceability Matrix

The versioning strategy ensures full traceability from deployment back to source code:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        TRACEABILITY CHAIN                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   Kubernetes Pod                                                             │
│        │                                                                     │
│        ▼                                                                     │
│   Image Tag: sha-a1b2c3d                                                    │
│        │                                                                     │
│        ▼                                                                     │
│   ECR Image: account.dkr.ecr.region.amazonaws.com/app:sha-a1b2c3d          │
│        │                                                                     │
│        ▼                                                                     │
│   GitHub Actions Run: #123                                                   │
│        │                                                                     │
│        ▼                                                                     │
│   Git Commit: a1b2c3d4e5f6...                                               │
│        │                                                                     │
│        ▼                                                                     │
│   Pull Request: #42 (feat/PROJ-123-new-feature)                          │
│        │                                                                     │
│        ▼                                                                     │
│   Jira Ticket: PROJ-123                                                      │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```