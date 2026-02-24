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
│                           BRANCHING MODEL                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   main ────●────●────●────●────●────●────●─────────────────► Production     │
│            │    ↑    │    ↑    │    ↑    │                                  │
│            │    │    │    │    │    │    │                                  │
│   dev  ────●────●────●────●────●────●────●────●────●───────► Development    │
│            │         ↑         ↑         ↑                                  │
│            │         │         │         │                                  │
│   feature/───●──●──●─┘         │         │                                  │
│            │                   │         │                                  │
│   bugfix/──────────●──●──●─────┘         │                                  │
│            │                             │                                  │
│   hotfix/────────────────────●──●──●─────┘                                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Branch Types

| Branch | Pattern | Purpose | Lifetime | Deploys To |
|--------|---------|---------|----------|------------|
| `main` | `main` | Production-ready code | Permanent | `prod` |
| `dev` | `dev` | Integration branch for development | Permanent | `dev`, `demo` |
| `feature/*` | `feature/<ticket>-<description>` | New feature development | Temporary | `test`, `sandbox` |
| `bugfix/*` | `bugfix/<ticket>-<description>` | Bug fixes for dev | Temporary | `test`, `sandbox` |
| `hotfix/*` | `hotfix/<ticket>-<description>` | Production emergency fixes | Temporary | `test` → `prod` |
| `release/*` | `release/v<version>` | Release preparation | Temporary | `demo` → `prod` |

### Branch Naming Convention

```
<type>/<ticket-id>-<short-description>

Examples:
  feature/PROJ-123-user-authentication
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
    
    subgraph Staging["🔶 Staging Tier"]
        DEMO[("demo<br/>Demo/UAT")]
    end
    
    subgraph Development["🔵 Development Tier"]
        DEV[("dev01<br/>Development")]
    end
    
    subgraph Testing["🟢 Testing Tier"]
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
| `demo` | UAT/Demo | `dev`, `release/*` | ❌ | ✅ | ✅ (1 reviewer) |
| `dev01` | Development | `dev` | ✅ | ✅ | ❌ |
| `test` | Integration Testing | `feature/*`, `bugfix/*` | ✅ (on PR) | ✅ | ❌ |
| `devops*` | Sandbox/Experimentation | Any | ❌ | ✅ | ❌ |

### Branch → Environment Deployment Matrix

```mermaid
flowchart LR
    subgraph Branches["📁 Branches"]
        MAIN["main"]
        DEV["dev"]
        FEAT["feature/*"]
        BUG["bugfix/*"]
        HOT["hotfix/*"]
        REL["release/*"]
    end
    
    subgraph Environments["🎯 Environments"]
        PROD_ENV["prod01"]
        DEMO_ENV["demo"]
        DEV_ENV["dev01"]
        TEST_ENV["test"]
        SANDBOX["devops* (sandbox)"]
    end
    
    MAIN -->|"manual + approval"| PROD_ENV
    MAIN -->|"manual"| DEMO_ENV
    DEV -->|"auto on merge"| DEV_ENV
    DEV -->|"manual"| DEMO_ENV
    FEAT -->|"auto on PR"| TEST_ENV
    FEAT -->|"manual"| SANDBOX
    BUG -->|"auto on PR"| TEST_ENV
    BUG -->|"manual"| SANDBOX
    HOT -->|"manual + approval"| PROD_ENV
    REL -->|"manual"| DEMO_ENV
    REL -->|"manual + approval"| PROD_ENV
```

---

## Versioning and Tagging Strategy

### Docker Image Tagging Schema

Every Docker image receives multiple tags for different use cases:

| Tag Type | Format | Example | Purpose |
|----------|--------|---------|---------|
| **Commit SHA** | `sha-<7-char>` | `sha-a1b2c3d` | Immutable, traceable to exact commit |
| **Branch** | `<branch-name>` | `dev`, `feature-xyz` | Latest from branch (mutable) |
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
    Dev->>GH: Push feature/PROJ-123
    GH->>CI: Trigger build
    CI->>ECR: Push sha-abc123
    CI->>ECR: Push pr-42
    CI->>K8s: Deploy to test env
    
    Note over Dev,K8s: Merge to Dev Flow
    Dev->>GH: Merge PR to dev
    GH->>CI: Trigger build
    CI->>ECR: Push sha-def456
    CI->>ECR: Push branch-dev
    CI->>ECR: Push dev-latest
    CI->>K8s: Auto-deploy to dev01
    
    Note over Dev,K8s: Release to Production Flow
    Dev->>GH: Create release v1.2.0
    GH->>CI: Trigger release build
    CI->>ECR: Push sha-ghi789
    CI->>ECR: Push v1.2.0
    CI->>ECR: Push latest
    CI->>K8s: Deploy to prod (with approval)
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
flowchart LR
    subgraph Detection["🔍 Issue Detection"]
        INCIDENT["Production Incident"]
    end
    
    subgraph Development["💻 Development"]
        HOTFIX["Create hotfix/*"]
        FIX["Implement Fix"]
        TEST_HOTFIX["Test in sandbox"]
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
│                              ARTIFACTS MANAGEMENT FLOW                                   │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│  ┌──────────────────────────────────┐       ┌──────────────────────────────────┐        │
│  │     APPLICATION REPOSITORY       │       │    INFRASTRUCTURE REPOSITORY     │        │
│  │   (e.g., 312826_my-service)      │       │     (312826_Infrastructure)      │        │
│  ├──────────────────────────────────┤       ├──────────────────────────────────┤        │
│  │                                  │       │                                  │        │
│  │  📁 src/                         │       │  📁 environments/                │        │
│  │  📁 tests/                       │       │      └── dev01/                  │        │
│  │  📄 Dockerfile                   │       │      └── prod01/                 │        │
│  │  📁 .github/                     │       │  📁 .github/                     │        │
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
│  │   │  sha-abc123     │  │  v1.2.0         │  │  latest         │  │◄─────┘            │
│  │   └─────────────────┘  └─────────────────┘  └─────────────────┘  │                   │
│  │                                                                  │                   │
│  └──────────────────────────────────────────────────────────────────┘                   │
│                                         │                                               │
│                                         │ PULL IMAGE                                    │
│                                         ▼                                               │
│  ┌──────────────────────────────────────────────────────────────────────────────────┐   │
│  │                            TARGET ENVIRONMENTS                                    │   │
│  │                                                                                   │   │
│  │   ┌────────────┐    ┌────────────┐    ┌────────────┐    ┌────────────┐           │   │
│  │   │   dev01    │    │    test    │    │    demo    │    │   prod01   │           │   │
│  │   │  (AWS EKS) │    │  (AWS EKS) │    │  (AWS EKS) │    │  (AWS EKS) │           │   │
│  │   └────────────┘    └────────────┘    └────────────┘    └────────────┘           │   │
│  │                                                                                   │   │
│  └──────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                          │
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
    branches: [main, dev, 'feature/*']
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
| **AWS ECR + S3** | Docker/OCI images, Universal packages | Native AWS integration, IAM-based auth, seamless EKS integration | Docker images only, AWS-specific |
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
| Universal/Generic Files | Zip archives, binaries, configs | Azure Artifacts, Artifactory, Nexus |
| Helm Charts | Kubernetes package management | ECR, Artifactory, Nexus |

---

## GitHub Actions Implementation

### Workflow File Structure

```
.github/
├── workflows/
│   ├── ci.yml                    # Main CI workflow
│   ├── cd-dev.yml                # Auto-deploy to dev
│   ├── cd-prod.yml               # Production deployment
│   ├── release.yml               # Release workflow
│   └── pr-preview.yml            # PR preview deployments
├── actions/
│   └── (reusable actions)
└── CODEOWNERS
```

### Main CI/CD Workflow

Create `.github/workflows/ci-cd.yml`:

```yaml
# =============================================================================
# CI/CD Workflow - Branch-Environment-Versioning Strategy
# =============================================================================
# Implements the branching and versioning strategy with automated deployments
# to appropriate environments based on branch and trigger type.
# =============================================================================

name: CI/CD Pipeline

on:
  push:
    branches:
      - main
      - dev
      - 'feature/**'
      - 'bugfix/**'
      - 'hotfix/**'
      - 'release/**'
    tags:
      - 'v*.*.*'
    paths-ignore:
      - '**.md'
      - 'docs/**'
      - '.vscode/**'

  pull_request:
    branches:
      - main
      - dev
    paths-ignore:
      - '**.md'
      - 'docs/**'

  workflow_dispatch:
    inputs:
      environment:
        description: 'Target environment for deployment'
        required: true
        type: choice
        options:
          - devops11
          - devops15
          - devops16
          - test
          - dev01
          - demo
          - prod01
        default: 'devops11'
      
      deploy:
        description: 'Deploy after build'
        required: false
        type: boolean
        default: true
      
      image-tag:
        description: 'Specific image tag to deploy (leave empty for new build)'
        required: false
        type: string
        default: ''

env:
  # Application Configuration
  APP_NAME: 'my-application'
  ECR_REPOSITORY: 'my-namespace/my-application'
  K8S_NAMESPACE: 'my-application'
  K8S_DEPLOYMENT_NAME: 'my-application'
  
  # Build Configuration
  PYTHON_VERSION: '3.11'
  WORKING_DIRECTORY: '.'

jobs:
  # ============================================
  # JOB 1: DETERMINE BUILD CONTEXT
  # ============================================
  context:
    name: Determine Context
    runs-on: ubuntu-latest
    outputs:
      environment: ${{ steps.context.outputs.environment }}
      should-deploy: ${{ steps.context.outputs.should_deploy }}
      should-build: ${{ steps.context.outputs.should_build }}
      image-tag: ${{ steps.tags.outputs.primary_tag }}
      additional-tags: ${{ steps.tags.outputs.additional_tags }}
      is-release: ${{ steps.context.outputs.is_release }}
      version: ${{ steps.version.outputs.version }}
      
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0  # Full history for version calculation

      - name: Determine Build Context
        id: context
        run: |
          EVENT="${{ github.event_name }}"
          REF="${{ github.ref }}"
          REF_NAME="${{ github.ref_name }}"
          
          echo "📋 Event: ${EVENT}"
          echo "📋 Ref: ${REF}"
          echo "📋 Ref Name: ${REF_NAME}"
          
          # Default values
          ENVIRONMENT="devops11"
          SHOULD_DEPLOY="false"
          SHOULD_BUILD="true"
          IS_RELEASE="false"
          
          # Manual dispatch - use inputs
          if [ "$EVENT" == "workflow_dispatch" ]; then
            ENVIRONMENT="${{ inputs.environment }}"
            SHOULD_DEPLOY="${{ inputs.deploy }}"
            if [ -n "${{ inputs.image-tag }}" ]; then
              SHOULD_BUILD="false"
            fi
          
          # Release tag (v*.*.*)
          elif [[ "$REF" == refs/tags/v* ]]; then
            ENVIRONMENT="prod01"
            SHOULD_DEPLOY="false"  # Requires manual approval
            IS_RELEASE="true"
          
          # Push to main branch
          elif [ "$REF" == "refs/heads/main" ]; then
            ENVIRONMENT="prod01"
            SHOULD_DEPLOY="false"  # Requires manual approval for prod
          
          # Push to dev branch
          elif [ "$REF" == "refs/heads/dev" ]; then
            ENVIRONMENT="dev01"
            SHOULD_DEPLOY="true"
          
          # Feature/bugfix branch push
          elif [[ "$REF_NAME" == feature/* ]] || [[ "$REF_NAME" == bugfix/* ]]; then
            ENVIRONMENT="test"
            SHOULD_DEPLOY="false"  # Deploy on PR, not push
          
          # Hotfix branch push
          elif [[ "$REF_NAME" == hotfix/* ]]; then
            ENVIRONMENT="test"
            SHOULD_DEPLOY="true"
          
          # Release branch push
          elif [[ "$REF_NAME" == release/* ]]; then
            ENVIRONMENT="demo"
            SHOULD_DEPLOY="true"
          
          # Pull request
          elif [ "$EVENT" == "pull_request" ]; then
            ENVIRONMENT="test"
            SHOULD_DEPLOY="true"
          fi
          
          echo "environment=${ENVIRONMENT}" >> $GITHUB_OUTPUT
          echo "should_deploy=${SHOULD_DEPLOY}" >> $GITHUB_OUTPUT
          echo "should_build=${SHOULD_BUILD}" >> $GITHUB_OUTPUT
          echo "is_release=${IS_RELEASE}" >> $GITHUB_OUTPUT
          
          echo "✅ Environment: ${ENVIRONMENT}"
          echo "✅ Should Deploy: ${SHOULD_DEPLOY}"
          echo "✅ Should Build: ${SHOULD_BUILD}"
          echo "✅ Is Release: ${IS_RELEASE}"

      - name: Calculate Version
        id: version
        run: |
          # Get latest tag
          LATEST_TAG=$(git describe --tags --abbrev=0 2>/dev/null || echo "v0.0.0")
          LATEST_VERSION=${LATEST_TAG#v}
          
          # For release tags, use the tag version
          if [[ "${{ github.ref }}" == refs/tags/v* ]]; then
            VERSION="${{ github.ref_name }}"
            VERSION="${VERSION#v}"
          else
            # Calculate next version based on branch type
            IFS='.' read -r MAJOR MINOR PATCH <<< "$LATEST_VERSION"
            
            REF_NAME="${{ github.ref_name }}"
            if [[ "$REF_NAME" == feature/* ]] || [[ "$REF_NAME" == release/* ]]; then
              # Feature/release = minor bump
              MINOR=$((MINOR + 1))
              PATCH=0
            else
              # Default = patch bump
              PATCH=$((PATCH + 1))
            fi
            
            VERSION="${MAJOR}.${MINOR}.${PATCH}"
          fi
          
          echo "version=${VERSION}" >> $GITHUB_OUTPUT
          echo "📦 Version: ${VERSION}"

      - name: Generate Image Tags
        id: tags
        run: |
          SHA_SHORT=$(echo "${{ github.sha }}" | cut -c1-7)
          REF_NAME="${{ github.ref_name }}"
          EVENT="${{ github.event_name }}"
          VERSION="${{ steps.version.outputs.version }}"
          
          # Primary tag is always the commit SHA
          PRIMARY_TAG="sha-${SHA_SHORT}"
          
          # Additional tags based on context
          ADDITIONAL_TAGS=""
          
          # Branch tag (sanitized)
          BRANCH_TAG=$(echo "$REF_NAME" | sed 's/[^a-zA-Z0-9._-]/-/g' | cut -c1-128)
          ADDITIONAL_TAGS="type=raw,value=branch-${BRANCH_TAG}"
          
          # Environment latest tag
          ENV="${{ steps.context.outputs.environment }}"
          ADDITIONAL_TAGS="${ADDITIONAL_TAGS}
          type=raw,value=${ENV}-latest"
          
          # PR tag
          if [ "$EVENT" == "pull_request" ]; then
            PR_NUM="${{ github.event.pull_request.number }}"
            ADDITIONAL_TAGS="${ADDITIONAL_TAGS}
          type=raw,value=pr-${PR_NUM}"
          fi
          
          # Release tags
          if [ "${{ steps.context.outputs.is_release }}" == "true" ]; then
            ADDITIONAL_TAGS="${ADDITIONAL_TAGS}
          type=raw,value=v${VERSION}
          type=raw,value=latest"
          fi
          
          # Latest for dev branch
          if [ "$REF_NAME" == "dev" ]; then
            ADDITIONAL_TAGS="${ADDITIONAL_TAGS}
          type=raw,value=dev-latest"
          fi
          
          # Latest for main branch
          if [ "$REF_NAME" == "main" ]; then
            ADDITIONAL_TAGS="${ADDITIONAL_TAGS}
          type=raw,value=stable"
          fi
          
          echo "primary_tag=${PRIMARY_TAG}" >> $GITHUB_OUTPUT
          echo "additional_tags<<EOF" >> $GITHUB_OUTPUT
          echo "${ADDITIONAL_TAGS}" >> $GITHUB_OUTPUT
          echo "EOF" >> $GITHUB_OUTPUT
          
          echo "🏷️ Primary Tag: ${PRIMARY_TAG}"
          echo "🏷️ Additional Tags:"
          echo "${ADDITIONAL_TAGS}"

  # ============================================
  # JOB 2: TEST & LINT
  # ============================================
  test:
    name: Test & Lint
    runs-on: ubuntu-latest
    if: needs.context.outputs.should-build == 'true'
    needs: context
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: ${{ env.PYTHON_VERSION }}
          cache: 'pip'

      - name: Install Dependencies
        working-directory: ${{ env.WORKING_DIRECTORY }}
        run: |
          python -m pip install --upgrade pip
          pip install -e ".[dev]"

      - name: Run Linting
        working-directory: ${{ env.WORKING_DIRECTORY }}
        run: |
          echo "🔍 Running linters..."
          ruff check src tests || true
          # Add your linting commands here

      - name: Run Tests
        working-directory: ${{ env.WORKING_DIRECTORY }}
        run: |
          echo "🧪 Running tests..."
          pytest --cov=src --cov-report=xml --cov-report=term-missing --cov-fail-under=80

      - name: Upload Coverage
        uses: actions/upload-artifact@v4
        with:
          name: coverage-report
          path: coverage.xml
          retention-days: 7

  # ============================================
  # JOB 3: SECURITY SCAN
  # ============================================
  security:
    name: Security Scan
    runs-on: ubuntu-latest
    if: needs.context.outputs.should-build == 'true'
    needs: context
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Run Trivy Scan
        uses: aquasecurity/trivy-action@0.28.0
        with:
          scan-type: 'fs'
          scan-ref: ${{ env.WORKING_DIRECTORY }}
          format: 'sarif'
          output: 'trivy-results.sarif'
          severity: 'CRITICAL,HIGH'

      - name: Upload Trivy Results
        uses: github/codeql-action/upload-sarif@v3
        if: always()
        with:
          sarif_file: 'trivy-results.sarif'

  # ============================================
  # JOB 4: BUILD & PUSH
  # ============================================
  build:
    name: Build & Push
    runs-on: ubuntu-latest
    needs: [context, test, security]
    if: needs.context.outputs.should-build == 'true'
    environment: ${{ needs.context.outputs.environment }}
    permissions:
      id-token: write
      contents: read
    outputs:
      image-uri: ${{ steps.build.outputs.image-uri }}
      image-digest: ${{ steps.build.outputs.image-digest }}
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure AWS Credentials
        uses: Accenture-NEU/312826_ci-cd/.github/actions/aws-oidc-auth@dev
        with:
          aws-account-id: ${{ vars.AWS_ACCOUNT_ID }}
          aws-region: ${{ vars.AWS_REGION }}
          environment: ${{ needs.context.outputs.environment }}

      - name: Build and Push to ECR
        id: build
        uses: Accenture-NEU/312826_ci-cd/.github/actions/docker-build-push-ecr@dev
        with:
          ecr-repository: ${{ env.ECR_REPOSITORY }}
          aws-region: ${{ vars.AWS_REGION }}
          dockerfile: ${{ env.WORKING_DIRECTORY }}/Dockerfile
          context: ${{ env.WORKING_DIRECTORY }}
          image-tag: ${{ needs.context.outputs.image-tag }}
          additional-tags: ${{ needs.context.outputs.additional-tags }}

      - name: Build Summary
        run: |
          echo "## 📦 Build Complete" >> $GITHUB_STEP_SUMMARY
          echo "" >> $GITHUB_STEP_SUMMARY
          echo "| Property | Value |" >> $GITHUB_STEP_SUMMARY
          echo "|----------|-------|" >> $GITHUB_STEP_SUMMARY
          echo "| Image URI | \`${{ steps.build.outputs.image-uri }}\` |" >> $GITHUB_STEP_SUMMARY
          echo "| Digest | \`${{ steps.build.outputs.image-digest }}\` |" >> $GITHUB_STEP_SUMMARY
          echo "| Primary Tag | \`${{ needs.context.outputs.image-tag }}\` |" >> $GITHUB_STEP_SUMMARY
          echo "| Version | \`${{ needs.context.outputs.version }}\` |" >> $GITHUB_STEP_SUMMARY
          echo "| Environment | ${{ needs.context.outputs.environment }} |" >> $GITHUB_STEP_SUMMARY

  # ============================================
  # JOB 5: DEPLOY
  # ============================================
  deploy:
    name: Deploy to ${{ needs.context.outputs.environment }}
    runs-on: ubuntu-latest
    needs: [context, build]
    if: needs.context.outputs.should-deploy == 'true'
    environment: 
      name: ${{ needs.context.outputs.environment }}
      url: ${{ steps.deploy.outputs.app-url }}
    permissions:
      id-token: write
      contents: read
    outputs:
      result: ${{ steps.deploy.outputs.result }}
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure AWS Credentials
        uses: Accenture-NEU/312826_ci-cd/.github/actions/aws-oidc-auth@dev
        with:
          aws-account-id: ${{ vars.AWS_ACCOUNT_ID }}
          aws-region: ${{ vars.AWS_REGION }}
          environment: ${{ needs.context.outputs.environment }}

      - name: Setup EKS Access
        id: eks-access
        uses: Accenture-NEU/312826_ci-cd/.github/actions/setup-eks-access@dev
        with:
          environment: ${{ needs.context.outputs.environment }}
          aws-region: ${{ vars.AWS_REGION }}
          whitelist-runner-ip: 'true'

      - name: Deploy to Kubernetes
        id: deploy
        uses: Accenture-NEU/312826_ci-cd/.github/actions/k8s-deploy@dev
        with:
          manifests-path: ${{ env.WORKING_DIRECTORY }}/k8s/
          namespace: ${{ env.K8S_NAMESPACE }}
          image: ${{ needs.build.outputs.image-uri }}
          image-placeholder: ${{ env.APP_NAME }}
          deployment-name: ${{ env.K8S_DEPLOYMENT_NAME }}
          use-kustomize: 'true'

      - name: Cleanup EKS Whitelist
        if: always()
        uses: Accenture-NEU/312826_ci-cd/.github/actions/eks-ip-whitelist@dev
        with:
          action: remove
          eks_cluster_name: ${{ steps.eks-access.outputs.eks-cluster-name }}
          aws_region: ${{ vars.AWS_REGION }}

      - name: Deployment Summary
        run: |
          echo "## 🚀 Deployment Complete" >> $GITHUB_STEP_SUMMARY
          echo "" >> $GITHUB_STEP_SUMMARY
          echo "| Property | Value |" >> $GITHUB_STEP_SUMMARY
          echo "|----------|-------|" >> $GITHUB_STEP_SUMMARY
          echo "| Environment | ${{ needs.context.outputs.environment }} |" >> $GITHUB_STEP_SUMMARY
          echo "| Image | \`${{ needs.build.outputs.image-uri }}\` |" >> $GITHUB_STEP_SUMMARY
          echo "| Cluster | ${{ steps.eks-access.outputs.eks-cluster-name }} |" >> $GITHUB_STEP_SUMMARY
          echo "| Version | \`${{ needs.context.outputs.version }}\` |" >> $GITHUB_STEP_SUMMARY

  # ============================================
  # JOB 6: CREATE RELEASE (for release tags)
  # ============================================
  release:
    name: Create GitHub Release
    runs-on: ubuntu-latest
    needs: [context, build]
    if: needs.context.outputs.is-release == 'true'
    permissions:
      contents: write
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Generate Release Notes
        id: notes
        run: |
          # Get commits since last tag
          LAST_TAG=$(git describe --tags --abbrev=0 HEAD^ 2>/dev/null || echo "")
          
          if [ -n "$LAST_TAG" ]; then
            COMMITS=$(git log ${LAST_TAG}..HEAD --pretty=format:"- %s (%h)" --no-merges)
          else
            COMMITS=$(git log --pretty=format:"- %s (%h)" --no-merges -20)
          fi
          
          echo "commits<<EOF" >> $GITHUB_OUTPUT
          echo "$COMMITS" >> $GITHUB_OUTPUT
          echo "EOF" >> $GITHUB_OUTPUT

      - name: Create Release
        uses: softprops/action-gh-release@v1
        with:
          tag_name: ${{ github.ref_name }}
          name: Release ${{ github.ref_name }}
          body: |
            ## 📦 Release ${{ github.ref_name }}
            
            ### Docker Image
            ```
            ${{ needs.build.outputs.image-uri }}
            ```
            
            ### Changes
            ${{ steps.notes.outputs.commits }}
            
            ### Deployment
            Deploy this release to production using:
            ```bash
            gh workflow run cd-prod.yml -f image-tag=${{ needs.context.outputs.image-tag }}
            ```
          draft: false
          prerelease: ${{ contains(github.ref_name, '-') }}
```

### Production Deployment Workflow

Create `.github/workflows/cd-prod.yml`:

```yaml
# =============================================================================
# Production Deployment Workflow
# =============================================================================
# This workflow handles production deployments with required approvals.
# It can deploy a newly built image or a specific existing image tag.
# =============================================================================

name: Deploy to Production

on:
  workflow_dispatch:
    inputs:
      image-tag:
        description: 'Image tag to deploy (e.g., sha-abc1234, v1.2.3)'
        required: true
        type: string
      
      dry-run:
        description: 'Dry-run mode (preview only)'
        required: false
        type: boolean
        default: false
      
      rollback-tag:
        description: 'Current tag for rollback reference'
        required: false
        type: string
        default: ''

env:
  ECR_REPOSITORY: 'my-namespace/my-application'
  K8S_NAMESPACE: 'my-application'
  K8S_DEPLOYMENT_NAME: 'my-application'
  ENVIRONMENT: 'prod01'

jobs:
  # ============================================
  # JOB 1: VALIDATE
  # ============================================
  validate:
    name: Validate Deployment
    runs-on: ubuntu-latest
    environment: 
      name: prod01
      # Production environment should have required reviewers configured
    permissions:
      id-token: write
      contents: read
    outputs:
      image-uri: ${{ steps.validate.outputs.image-uri }}
      current-image: ${{ steps.current.outputs.image }}
    
    steps:
      - name: Configure AWS Credentials
        uses: Accenture-NEU/312826_ci-cd/.github/actions/aws-oidc-auth@dev
        with:
          aws-account-id: ${{ vars.AWS_ACCOUNT_ID }}
          aws-region: ${{ vars.AWS_REGION }}
          environment: ${{ env.ENVIRONMENT }}

      - name: Validate Image Exists
        id: validate
        run: |
          ACCOUNT_ID="${{ vars.AWS_ACCOUNT_ID }}"
          REGION="${{ vars.AWS_REGION }}"
          REPO="${{ env.ECR_REPOSITORY }}"
          TAG="${{ inputs.image-tag }}"
          
          IMAGE_URI="${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com/${REPO}:${TAG}"
          
          echo "🔍 Validating image: ${IMAGE_URI}"
          
          # Check if image exists
          if aws ecr describe-images \
            --repository-name "${REPO}" \
            --image-ids imageTag="${TAG}" \
            --region "${REGION}" > /dev/null 2>&1; then
            echo "✅ Image found"
            echo "image-uri=${IMAGE_URI}" >> $GITHUB_OUTPUT
          else
            echo "❌ Image not found: ${IMAGE_URI}"
            exit 1
          fi

      - name: Get Current Deployment Image
        id: current
        run: |
          # This would query the current deployment to get rollback info
          echo "image=unknown" >> $GITHUB_OUTPUT

  # ============================================
  # JOB 2: DEPLOY
  # ============================================
  deploy:
    name: Deploy to Production
    runs-on: ubuntu-latest
    needs: validate
    environment: 
      name: prod01
    permissions:
      id-token: write
      contents: read
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure AWS Credentials
        uses: Accenture-NEU/312826_ci-cd/.github/actions/aws-oidc-auth@dev
        with:
          aws-account-id: ${{ vars.AWS_ACCOUNT_ID }}
          aws-region: ${{ vars.AWS_REGION }}
          environment: ${{ env.ENVIRONMENT }}

      - name: Setup EKS Access
        id: eks-access
        uses: Accenture-NEU/312826_ci-cd/.github/actions/setup-eks-access@dev
        with:
          environment: ${{ env.ENVIRONMENT }}
          aws-region: ${{ vars.AWS_REGION }}
          whitelist-runner-ip: 'true'

      - name: Deploy to Kubernetes
        id: deploy
        uses: Accenture-NEU/312826_ci-cd/.github/actions/k8s-deploy@dev
        with:
          manifests-path: k8s/
          namespace: ${{ env.K8S_NAMESPACE }}
          image: ${{ needs.validate.outputs.image-uri }}
          image-placeholder: my-application
          deployment-name: ${{ env.K8S_DEPLOYMENT_NAME }}
          use-kustomize: 'true'
          dry-run: ${{ inputs.dry-run && 'true' || 'false' }}

      - name: Cleanup
        if: always()
        uses: Accenture-NEU/312826_ci-cd/.github/actions/eks-ip-whitelist@dev
        with:
          action: remove
          eks_cluster_name: ${{ steps.eks-access.outputs.eks-cluster-name }}
          aws_region: ${{ vars.AWS_REGION }}

      - name: Production Deployment Summary
        if: inputs.dry-run != true
        run: |
          echo "## 🚀 Production Deployment Complete" >> $GITHUB_STEP_SUMMARY
          echo "" >> $GITHUB_STEP_SUMMARY
          echo "| Property | Value |" >> $GITHUB_STEP_SUMMARY
          echo "|----------|-------|" >> $GITHUB_STEP_SUMMARY
          echo "| Environment | production |" >> $GITHUB_STEP_SUMMARY
          echo "| Image | \`${{ needs.validate.outputs.image-uri }}\` |" >> $GITHUB_STEP_SUMMARY
          echo "| Tag | \`${{ inputs.image-tag }}\` |" >> $GITHUB_STEP_SUMMARY
          echo "| Previous Image | \`${{ needs.validate.outputs.current-image }}\` |" >> $GITHUB_STEP_SUMMARY
          echo "" >> $GITHUB_STEP_SUMMARY
          echo "### 🔄 Rollback Command" >> $GITHUB_STEP_SUMMARY
          echo "\`\`\`bash" >> $GITHUB_STEP_SUMMARY
          echo "gh workflow run cd-prod.yml -f image-tag=<previous-tag>" >> $GITHUB_STEP_SUMMARY
          echo "\`\`\`" >> $GITHUB_STEP_SUMMARY
```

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
│   Pull Request: #42 (feature/PROJ-123-new-feature)                          │
│        │                                                                     │
│        ▼                                                                     │
│   Jira Ticket: PROJ-123                                                      │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Label Strategy for Kubernetes

Add labels to all Kubernetes resources for traceability:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-application
  labels:
    # Standard Kubernetes labels
    app.kubernetes.io/name: my-application
    app.kubernetes.io/version: "1.2.3"
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: my-system
    app.kubernetes.io/managed-by: github-actions
    
    # Traceability labels
    git.commit: "a1b2c3d"
    git.branch: "main"
    git.repository: "org/repo"
    github.run-id: "123456789"
    github.run-number: "42"
    
    # Environment labels
    environment: production
    deploy.timestamp: "2024-01-15T10:30:00Z"
```

---

## Best Practices

### 1. Branch Protection Rules

Configure these in GitHub repository settings:

| Branch | Required Reviews | Status Checks | Linear History | Force Push |
|--------|------------------|---------------|----------------|------------|
| `main` | 2 | ✅ All CI | ✅ | ❌ |
| `dev` | 1 | ✅ All CI | ❌ | ❌ |
| `release/*` | 1 | ✅ All CI | ✅ | ❌ |

### 2. Environment Protection Rules

Configure in GitHub Environment settings:

| Environment | Required Reviewers | Wait Timer | Deployment Branches |
|-------------|-------------------|------------|---------------------|
| `prod01` | 2 (tech leads) | 5 min | `main`, `hotfix/*`, `release/*` |
| `demo` | 1 | - | `dev`, `release/*` |
| `dev01` | - | - | `dev` |
| `test` | - | - | All |
| `devops*` | - | - | All |

### 3. Commit Message Convention

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <description>

[optional body]

[optional footer(s)]

Types:
  feat:     New feature (minor version bump)
  fix:      Bug fix (patch version bump)
  docs:     Documentation only
  style:    Formatting, no code change
  refactor: Code restructuring
  perf:     Performance improvement
  test:     Adding tests
  chore:    Build/tooling changes
  
Examples:
  feat(auth): add OAuth2 support
  fix(api): resolve timeout on /health endpoint
  BREAKING CHANGE: remove deprecated v1 endpoints
```

### 4. Rollback Procedure

```bash
# 1. Identify the last known good tag
gh api /repos/{owner}/{repo}/actions/runs \
  --jq '.workflow_runs[] | select(.conclusion=="success") | {id, head_sha}'

# 2. Deploy the previous version
gh workflow run cd-prod.yml \
  -f image-tag=sha-<previous-commit> \
  -f rollback-tag=sha-<current-commit>

# 3. Create incident record
# Document the rollback with:
# - Timeline
# - Root cause
# - Impact assessment
# - Prevention measures
```

### 5. Image Lifecycle Management

```yaml
# ECR Lifecycle Policy
{
  "rules": [
    {
      "rulePriority": 1,
      "description": "Keep tagged releases forever",
      "selection": {
        "tagStatus": "tagged",
        "tagPrefixList": ["v"],
        "countType": "imageCountMoreThan",
        "countNumber": 9999
      },
      "action": { "type": "expire" }
    },
    {
      "rulePriority": 2,
      "description": "Keep environment-latest tags",
      "selection": {
        "tagStatus": "tagged",
        "tagPrefixList": ["prod-", "dev-", "demo-"],
        "countType": "imageCountMoreThan",
        "countNumber": 10
      },
      "action": { "type": "expire" }
    },
    {
      "rulePriority": 3,
      "description": "Keep last 50 sha-* tags",
      "selection": {
        "tagStatus": "tagged",
        "tagPrefixList": ["sha-"],
        "countType": "imageCountMoreThan",
        "countNumber": 50
      },
      "action": { "type": "expire" }
    },
    {
      "rulePriority": 4,
      "description": "Expire pr-* tags after 14 days",
      "selection": {
        "tagStatus": "tagged",
        "tagPrefixList": ["pr-"],
        "countType": "sinceImagePushed",
        "countUnit": "days",
        "countNumber": 14
      },
      "action": { "type": "expire" }
    }
  ]
}
```

---

## Quick Reference Card

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      BRANCH-ENVIRONMENT-VERSIONING                           │
│                           QUICK REFERENCE                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  BRANCHES                         ENVIRONMENTS                               │
│  ─────────                        ────────────                               │
│  main ────────────────────────►   prod01 (manual + approval)                │
│  dev ─────────────────────────►   dev01 (auto on merge)                     │
│  feature/* / bugfix/* ────────►   test (auto on PR)                         │
│  hotfix/* ────────────────────►   test → prod01 (fast track)                │
│  release/* ───────────────────►   demo → prod01                             │
│  any ─────────────────────────►   devops* (manual, sandbox)                 │
│                                                                              │
│  IMAGE TAGS                       PURPOSE                                    │
│  ──────────                       ───────                                    │
│  sha-abc1234                      Immutable commit reference                 │
│  branch-<name>                    Latest from branch                         │
│  pr-42                            Pull request preview                       │
│  v1.2.3                           Semantic version (release)                 │
│  <env>-latest                     Latest deployed to env                     │
│  latest                           Latest production release                  │
│                                                                              │
│  COMMANDS                                                                    │
│  ────────                                                                    │
│  # Deploy specific tag to sandbox                                            │
│  gh workflow run ci-cd.yml -f environment=devops11 -f image-tag=sha-xxx     │
│                                                                              │
│  # Deploy to production                                                      │
│  gh workflow run cd-prod.yml -f image-tag=sha-xxx                           │
│                                                                              │
│  # Create release                                                            │
│  git tag -a v1.2.3 -m "Release v1.2.3" && git push origin v1.2.3            │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Appendix: GitHub Environment Configuration

### Required Environment Variables

Set these in each GitHub Environment's settings:

| Variable | Description | Example |
|----------|-------------|---------|
| `AWS_ACCOUNT_ID` | AWS Account ID | `123456789012` |
| `AWS_REGION` | AWS Region | `us-east-1` |

### OIDC Configuration

Ensure your AWS IAM role trust policy allows the GitHub OIDC provider:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<account>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:<org>/<repo>:environment:<env>"
        }
      }
    }
  ]
}
```
