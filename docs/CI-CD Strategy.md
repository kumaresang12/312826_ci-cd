# Branch-Environment-Versioning Strategy

This document defines the comprehensive branching, environment mapping, and Docker image versioning strategy for containerized applications deployed to Kubernetes.

## Table of Contents

- [Overview](#overview)
- [Branching Strategy](#branching-strategy)
- [Environment Mapping](#environment-mapping)
- [Versioning and Tagging Strategy](#versioning-and-tagging-strategy)
- [Workflow Diagrams](#workflow-diagrams)
- [Artifacts Management](#artifacts-management)
- [GitHub Actions Implementation](#github-actions-implementation)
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
        DEMO[("demo<br/>Demo/UAT/Performance")]
    end
    
    subgraph Development["🔵 Development Tier"]
        DEV[("dev01<br/>Development")]
        TEST[("test<br/>Integration Testing")]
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

| Environment | Purpose | Branch Source | Auto Deploy | Manual Deploy | Approval Required |
|-------------|---------|---------------|-------------|---------------|-------------------|
| `prod01` | Production | `main` | ❌ | ✅ | ✅ (2 reviewers) |
| `demo` | Demo | `dev`, `release/*` | ❌ | ✅ | ✅ (1 reviewer) |
| `uat` | UAT | `dev`, `release/*` | ❌ | ✅ | ✅ (1 reviewer) |
| `perf` | Performance Testing | `dev`, `release/*` | ❌ | ✅ | ✅ (1 reviewer) |
| `dev01` | Development | `dev` | ✅ | ✅ | ❌ |
| `test` | Integration Testing | `feat/*`, `bugfix/*` | ✅ (on PR) | ✅ | ❌ |
| `devops*` | Sandbox/Experimentation | Any | ❌ | ✅ | ❌ |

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
        PROD_ENV["prod"]
        UAT_ENV["uat"]
        DEMO_ENV["demo"]
        PERF_ENV["performance"]
        DEV_ENV["dev01"]
        TEST_ENV["test"]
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
    GH->>CI: Trigger build
    CI->>ECR: Push sha-abc123
    CI->>ECR: Push pr-42
    ECR->>K8s: Manual deploy to sandbox env
    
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
│  │ │   dev01    │  │    test    │  │    demo    │  │   prod01   │   │      │            │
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
        options: [dev01, test, demo, prod01]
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