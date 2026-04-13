# Build-Once-Deploy-Many Strategy

This document defines the strategy for implementing a **build-once-deploy-many** pattern for containerized applications deployed to Kubernetes across multiple AWS accounts.

> **Related Documentation:**
> - [GitHub Environments Configuration](./GitHub-Environments-Configuration.md) - How to configure GitHub Environments and repository variables

## Table of Contents

- [Overview](#overview)
- [Current State Analysis](#current-state-analysis)
- [Target Architecture](#target-architecture)
- [Artifact Management Strategy](#artifact-management-strategy)
  - [Docker Images](#docker-images)
  - [Kubernetes Manifests & Helm Charts](#kubernetes-manifests--helm-charts)
- [Repository Structure](#repository-structure)
- [Pipeline Architecture](#pipeline-architecture)
- [Implementation Guide](#implementation-guide)
- [Rollback Strategy](#rollback-strategy)
- [Security Considerations](#security-considerations)

---

## Overview

The **build-once-deploy-many** principle ensures:

1. **Immutable artifacts** - Build artifacts exactly once, deploy the same artifact everywhere
2. **Environment parity** - Same code runs in all environments, only configuration differs
3. **Traceability** - Every deployment can be traced to a specific build and commit
4. **Auditability** - Centralized control over what gets deployed where
5. **No cross-account runtime dependencies** - Each account is self-contained at runtime

### Key Constraints

| Constraint | Solution |
|------------|----------|
| No GitOps (ArgoCD) | Push-based deployments via GitHub Actions |
| Avoid cross-account ECR at runtime | Image replication to each account's ECR during promotion |
| Distributed source repositories | Centralized artifact registry + deployment repository |
| Limited cross-repo access | Artifact-based handoff (not source-based) |

---

## Current State Analysis

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           CURRENT STATE                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐                     │
│  │ App Repo A   │   │ App Repo B   │   │ App Repo C   │                     │
│  │ (has build)  │   │ (has build)  │   │ (has build)  │                     │
│  └──────┬───────┘   └──────┬───────┘   └──────┬───────┘                     │
│         │                  │                  │                             │
│         └────────────┬─────┴──────────────────┘                             │
│                      │                                                      │
│                      ▼                                                      │
│         ┌────────────────────────────┐                                      │
│         │   Per-Account ECR          │  ← Images isolated per account       │
│         │   (not shared)             │                                      │
│         └────────────────────────────┘                                      │
│                      │                                                      │
│                      ▼                                                      │
│         ╔════════════════════════════╗                                      │
│         ║   PROBLEM: Rebuild per     ║                                      │
│         ║   environment or complex   ║                                      │
│         ║   cross-account ECR setup  ║                                      │
│         ╚════════════════════════════╝                                      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Current Pain Points:**
- Applications rebuild for each environment deployment
- K8s manifests live in source repos, not versioned as artifacts
- No central visibility into what's deployed where
- Difficult to audit deployments or perform rollbacks

---

## Target Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                    BUILD-ONCE-DEPLOY-MANY ARCHITECTURE                              │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │                          BUILD PHASE (Once)                                 │    │
│  │  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐                     │    │
│  │  │ App Repo A   │   │ App Repo B   │   │ App Repo C   │                     │    │
│  │  │              │   │              │   │              │                     │    │
│  │  │ ┌──────────┐ │   │ ┌──────────┐ │   │ ┌──────────┐ │                     │    │
│  │  │ │build.yml │ │   │ │build.yml │ │   │ │build.yml │ │                     │    │
│  │  │ └────┬─────┘ │   │ └────┬─────┘ │   │ └────┬─────┘ │                     │    │
│  │  └──────┼───────┘   └──────┼───────┘   └──────┼───────┘                     │    │
│  │         │                  │                  │                             │    │
│  │         └────────────┬─────┴──────────────────┘                             │    │
│  │                      │ Build Artifacts                                      │    │
│  │                      ▼                                                      │    │
│  │  ┌───────────────────────────────────────────────────────────────────────┐  │    │
│  │  │              CENTRAL ARTIFACT STORAGE (Dev Account)                   │  │    │
│  │  │  ┌─────────────────────────────┐  ┌────────────────────────────────┐  │  │    │
│  │  │  │     DEV ACCOUNT ECR         │  │    S3 ARTIFACT BUCKET          │  │  │    │
│  │  │  │  (Source of Truth Images)   │  │  (Manifests, Helm, Metadata)   │  │  │    │
│  │  │  │                             │  │                                │  │  │    │
│  │  │  │  sre-devops/app-a:v1.2.3   │  │  s3://artifacts/app-a/v1.2.3/  │  │  │    │
│  │  │  │  sre-devops/app-b:sha-xxx  │  │    ├── manifests.tar.gz        │  │  │    │
│  │  │  │  sre-devops/app-c:v2.0.0   │  │    ├── helm-chart.tgz          │  │  │    │
│  │  │  │                             │  │    └── artifact-manifest.json  │  │  │    │
│  │  │  └─────────────────────────────┘  └────────────────────────────────┘  │  │    │
│  │  └───────────────────────────────────────────────────────────────────────┘  │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                             │                                       │
│  ═══════════════════════════════════════════╪═══════════════════════════════════    │
│                                             │                                       │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │                    DEPLOY PHASE (Promotion Pipeline)                        │    │
│  │                                                                             │    │
│  │     ┌──────────────────────────────────────────────────────────────────┐    │    │
│  │     │            312826_ci-cd (Centralized Deploy Repo)                │    │    │
│  │     │                                                                  │    │    │
│  │     │  .github/workflows/                                              │    │    │
│  │     │      ├── promote-artifact.yml      # Promote between accounts   │    │    │
│  │     │      ├── deploy-to-environment.yml # Deploy to specific env     │    │    │
│  │     │      └── rollback.yml              # Emergency rollback          │    │    │
│  │     │                                                                  │    │    │
│  │     │  deployments/                      # Deployment state tracking   │    │    │
│  │     │      ├── sandbox/                                                │    │    │
│  │     │      ├── dev/                                                    │    │    │
│  │     │      ├── staging/                                                │    │    │
│  │     │      └── production/                                             │    │    │
│  │     └──────────────────────────────────────────────────────────────────┘    │    │
│  │                                             │                               │    │
│  │                                             │ Promote & Deploy              │    │
│  │                                             ▼                               │    │
│  │  ┌────────────────────────────────────────────────────────────────────────┐ │    │
│  │  │                     PER-ACCOUNT RESOURCES                              │ │    │
│  │  │                                                                        │ │    │
│  │  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐         │ │    │
│  │  │  │  SANDBOX        │  │  DEV            │  │  STAGING        │         │ │    │
│  │  │  │  ┌───────────┐  │  │  ┌───────────┐  │  │  ┌───────────┐  │ ┌─────┐ │ │    │
│  │  │  │  │   ECR     │◄─┼──┼──│    ECR    │──┼──┼─►│    ECR    │  │ │PROD │ │ │    │
│  │  │  │  │ (replica) │  │  │  │ (source)  │  │  │  │ (replica) │  │ │     │ │ │    │
│  │  │  │  └─────┬─────┘  │  │  └─────┬─────┘  │  │  └─────┬─────┘  │ │ ECR │ │ │    │
│  │  │  │        │        │  │        │        │  │        │        │ │     │ │ │    │
│  │  │  │        ▼        │  │        ▼        │  │        ▼        │ │     │ │ │    │
│  │  │  │  ┌───────────┐  │  │  ┌───────────┐  │  │  ┌───────────┐  │ │ EKS │ │ │    │
│  │  │  │  │    EKS    │  │  │  │    EKS    │  │  │  │    EKS    │  │ │     │ │ │    │
│  │  │  │  └───────────┘  │  │  └───────────┘  │  │  └───────────┘  │ └─────┘ │ │    │
│  │  │  └─────────────────┘  └─────────────────┘  └─────────────────┘         │ │    │
│  │  └────────────────────────────────────────────────────────────────────────┘ │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## Artifact Management Strategy

### Docker Images

#### Strategy: ECR Image Replication on Promotion

Instead of cross-account ECR access at runtime, we **replicate images to each account's ECR during promotion**. This keeps each account self-contained.

**Why not cross-account ECR?**
- Simpler IAM policies per account
- No runtime cross-account dependencies
- Faster image pulls (same region/account)
- Better blast radius isolation
- Aligns with your constraint requirements

**Image Lifecycle:**

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                        IMAGE REPLICATION FLOW                                    │
├──────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   1. BUILD (App Repo)                                                            │
│                                                                                  │
│      [App Repo] ──build──► [DEV ECR: app:sha-abc123]                             │
│                            [DEV ECR: app:v1.2.3] (if tagged release)             │
│                                                                                  │
│   2. PROMOTE TO STAGING (Central Repo)                                           │
│                                                                                  │
│      [DEV ECR: app:v1.2.3] ──crane copy──► [STAGING ECR: app:v1.2.3]             │
│                                                                                  │
│   3. PROMOTE TO PRODUCTION (Central Repo)                                        │
│                                                                                  │
│      [STAGING ECR: app:v1.2.3] ──crane copy──► [PROD ECR: app:v1.2.3]            │
│                                                                                  │
│   Note: Using crane/skopeo for cross-account copy without docker pull/push       │
│                                                                                  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

**Tools for Image Replication:**
- [crane](https://github.com/google/go-containerregistry/tree/main/cmd/crane) - Lightweight, no Docker daemon needed
- [skopeo](https://github.com/containers/skopeo) - Full-featured, OCI-compliant
- AWS ECR replication (managed, but less control)

### Kubernetes Manifests & Helm Charts

#### Strategy: S3 Artifact Bucket with Versioning

Store non-image artifacts (manifests, Helm charts, config) in a **versioned S3 bucket** in the Dev account, accessible from all accounts.

**S3 Bucket Structure:**

```
s3://312826-riai-deployment-artifacts/
├── applications/
│   ├── golden-fastapi-template/
│   │   ├── v1.0.0/
│   │   │   ├── artifact-manifest.json      # Metadata about this release
│   │   │   ├── k8s-manifests.tar.gz        # Raw K8s manifests
│   │   │   └── helm-chart.tgz              # Packaged Helm chart (if applicable)
│   │   ├── v1.1.0/
│   │   │   └── ...
│   │   └── latest -> v1.1.0                # Symlink/marker to latest version
│   │
│   ├── another-service/
│   │   └── ...
│   │
│   └── ...
│
├── shared-charts/                          # Shared Helm charts library
│   ├── base-service/
│   │   ├── 1.0.0/
│   │   │   └── base-service-1.0.0.tgz
│   │   └── 1.1.0/
│   │       └── base-service-1.1.0.tgz
│   └── ...
│
└── promotions/                             # Promotion audit trail
    ├── 2026-04-08/
    │   ├── golden-fastapi-template-v1.0.0-staging.json
    │   └── golden-fastapi-template-v1.0.0-prod.json
    └── ...
```

**Artifact Manifest Schema (`artifact-manifest.json`):**

```json
{
  "$schema": "https://riai.accenture.com/schemas/artifact-manifest-v1.json",
  "apiVersion": "v1",
  "artifact": {
    "name": "golden-fastapi-template",
    "version": "1.2.3",
    "type": "application"
  },
  "build": {
    "repository": "Accenture-NEU/312826_architecture_blueprints",
    "commitSha": "abc123def456",
    "branch": "main",
    "buildNumber": 42,
    "buildTimestamp": "2026-04-08T10:30:00Z",
    "workflowRunId": 123456789
  },
  "images": [
    {
      "name": "golden-fastapi-template",
      "registry": "123456789.dkr.ecr.eu-west-1.amazonaws.com",
      "repository": "sre-devops/golden-fastapi-template",
      "tag": "v1.2.3",
      "digest": "sha256:abc123..."
    }
  ],
  "artifacts": {
    "manifests": "k8s-manifests.tar.gz",
    "helmChart": "helm-chart.tgz"
  },
  "dependencies": {
    "baseChart": "base-service:1.1.0"
  },
  "metadata": {
    "team": "sre-devops",
    "jiraTicket": "RIAI-1234"
  }
}
```

**Artifact Types Supported:**

| Artifact Type | Storage | Format | Notes |
|---------------|---------|--------|-------|
| Docker Images | ECR (per account) | OCI Image | Replicated on promotion |
| K8s Manifests | S3 Bucket | `.tar.gz` of YAML files | Supports kustomize overlays |
| Helm Charts | S3 Bucket | `.tgz` (helm package) | Can also use ECR OCI support |
| Environment Configs | Git (312826_ci-cd) | YAML/JSON | Per-environment values |

---

## Repository Structure

### Application Repositories (Build)

Each application repository contains only **build logic**, no deployment:

```
312826_my-application/
├── src/                          # Application source code
├── tests/
├── Dockerfile
├── k8s/                          # K8s manifests (packaged as artifact)
│   ├── base/
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   └── kustomization.yaml
│   └── components/               # Optional kustomize components
│       ├── high-availability/
│       └── observability/
├── helm/                         # Helm chart (if using Helm)
│   └── my-application/
│       ├── Chart.yaml
│       ├── values.yaml
│       └── templates/
├── .github/
│   └── workflows/
│       └── build.yml             # Build-only workflow
└── artifact-config.yaml          # Artifact packaging configuration
```

**`artifact-config.yaml`:**

```yaml
apiVersion: riai.accenture.com/v1
kind: ArtifactConfig

artifact:
  name: my-application
  team: sre-devops

docker:
  repository: sre-devops/my-application
  dockerfile: Dockerfile
  context: .

packaging:
  type: kustomize  # or 'helm' or 'manifests'
  path: k8s/
  
  # For Helm
  # type: helm
  # path: helm/my-application/
```

### Centralized Deployment Repository (312826_ci-cd)

The CI-CD repository becomes the **deployment control plane**:

```
312826_ci-cd/
├── .github/
│   └── workflows/
│       ├── build/                        # Reusable build workflows (existing)
│       │   ├── py-k8s-build-deploy.yml
│       │   └── py-helm-build-deploy.yml
│       │
│       ├── deploy/                       # NEW: Deployment workflows
│       │   ├── promote-artifact.yml      # Promote between accounts
│       │   ├── deploy-application.yml    # Deploy to specific environment
│       │   ├── deploy-all.yml            # Deploy multiple apps
│       │   └── rollback.yml              # Emergency rollback
│       │
│       └── registry/                     # NEW: Artifact registry management
│           ├── package-artifacts.yml     # Called by app repos after build
│           └── sync-ecr.yml              # Replicate images between accounts
│
├── deployments/                          # NEW: Deployment state & configs
│   ├── applications/                     # Per-application configs
│   │   ├── golden-fastapi-template/
│   │   │   ├── config.yaml               # Application deployment config
│   │   │   └── environments/             # Environment-specific values
│   │   │       ├── sandbox.yaml
│   │   │       ├── dev.yaml
│   │   │       ├── staging.yaml
│   │   │       └── production.yaml
│   │   └── another-service/
│   │       └── ...
│   │
│   └── state/                            # Deployment state tracking
│       ├── sandbox/
│       │   └── devops11.yaml             # What's deployed in devops11
│       ├── dev/
│       │   └── dev01.yaml
│       ├── staging/
│       │   └── staging01.yaml
│       └── production/
│           └── prod01.yaml
│
├── scripts/
│   ├── promote.sh                        # Cross-account image replication
│   ├── deploy.sh                         # Deployment helper
│   └── rollback.sh                       # Rollback helper
│
└── docs/
    └── Build-Once-Deploy-Many-Strategy.md  # This document
```

---

## Pipeline Architecture

### Phase 1: Build Pipeline (Application Repo)

```yaml
# .github/workflows/build.yml (in application repository)
name: Build Application

on:
  push:
    branches: [main, dev]
    tags: ['v*']
  pull_request:
    branches: [main, dev]

jobs:
  build:
    runs-on: ubuntu-latest
    outputs:
      image-tag: ${{ steps.meta.outputs.version }}
      artifact-version: ${{ steps.version.outputs.version }}
      
    steps:
      - uses: actions/checkout@v4
      
      - name: Determine version
        id: version
        run: |
          if [[ $GITHUB_REF == refs/tags/v* ]]; then
            echo "version=${GITHUB_REF#refs/tags/}" >> $GITHUB_OUTPUT
          else
            echo "version=sha-${GITHUB_SHA:0:7}" >> $GITHUB_OUTPUT
          fi
      
      # ... test and lint steps ...
      
      - name: Build and push to DEV ECR
        uses: docker/build-push-action@v5
        with:
          push: true
          tags: |
            ${{ env.DEV_ECR }}/${{ env.IMAGE_NAME }}:${{ steps.version.outputs.version }}
      
      - name: Package manifests
        run: |
          tar -czvf k8s-manifests.tar.gz k8s/
      
      - name: Create artifact manifest
        run: |
          cat > artifact-manifest.json << EOF
          {
            "artifact": {
              "name": "${{ env.APP_NAME }}",
              "version": "${{ steps.version.outputs.version }}"
            },
            "build": {
              "repository": "${{ github.repository }}",
              "commitSha": "${{ github.sha }}",
              "branch": "${{ github.ref_name }}",
              "buildTimestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
              "workflowRunId": ${{ github.run_id }}
            },
            "images": [{
              "name": "${{ env.APP_NAME }}",
              "tag": "${{ steps.version.outputs.version }}",
              "digest": "${{ steps.docker.outputs.digest }}"
            }]
          }
          EOF
      
      - name: Upload artifacts to S3
        run: |
          VERSION="${{ steps.version.outputs.version }}"
          aws s3 cp artifact-manifest.json s3://312826-riai-deployment-artifacts/applications/${{ env.APP_NAME }}/${VERSION}/
          aws s3 cp k8s-manifests.tar.gz s3://312826-riai-deployment-artifacts/applications/${{ env.APP_NAME }}/${VERSION}/

  # Notify central repo of new artifact (optional)
  notify:
    needs: build
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    steps:
      - name: Trigger artifact registration
        uses: peter-evans/repository-dispatch@v2
        with:
          token: ${{ secrets.CI_CD_REPO_TOKEN }}
          repository: Accenture-NEU/312826_ci-cd
          event-type: artifact-published
          client-payload: |
            {
              "application": "${{ env.APP_NAME }}",
              "version": "${{ needs.build.outputs.artifact-version }}",
              "repository": "${{ github.repository }}"
            }
```

### Phase 2: Promote Pipeline (Central Repo)

```yaml
# 312826_ci-cd/.github/workflows/deploy/promote-artifact.yml
name: Promote Artifact

on:
  workflow_dispatch:
    inputs:
      application:
        description: 'Application name'
        required: true
        type: choice
        options:
          - golden-fastapi-template
          - another-service
      version:
        description: 'Version to promote (e.g., v1.2.3)'
        required: true
      source-account:
        description: 'Source AWS account'
        required: true
        type: choice
        options:
          - dev
          - staging
      target-account:
        description: 'Target AWS account'
        required: true
        type: choice
        options:
          - staging
          - production

permissions:
  id-token: write
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    outputs:
      image-digest: ${{ steps.validate.outputs.digest }}
    steps:
      - name: Validate artifact exists
        id: validate
        run: |
          # Check S3 artifact exists
          aws s3 ls s3://312826-riai-deployment-artifacts/applications/${{ inputs.application }}/${{ inputs.version }}/artifact-manifest.json
          
          # Get image digest for validation
          MANIFEST=$(aws s3 cp s3://312826-riai-deployment-artifacts/applications/${{ inputs.application }}/${{ inputs.version }}/artifact-manifest.json -)
          DIGEST=$(echo $MANIFEST | jq -r '.images[0].digest')
          echo "digest=$DIGEST" >> $GITHUB_OUTPUT

  replicate-image:
    needs: validate
    runs-on: ubuntu-latest
    steps:
      - name: Configure AWS credentials (source)
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::${{ env.SOURCE_ACCOUNT_ID }}:role/github-actions-ecr-read
          aws-region: eu-west-1
      
      - name: Login to source ECR
        run: |
          aws ecr get-login-password | crane auth login ${{ env.SOURCE_ECR }} -u AWS --password-stdin
      
      - name: Configure AWS credentials (target)
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::${{ env.TARGET_ACCOUNT_ID }}:role/github-actions-ecr-push
          aws-region: eu-west-1
      
      - name: Login to target ECR
        run: |
          aws ecr get-login-password | crane auth login ${{ env.TARGET_ECR }} -u AWS --password-stdin
      
      - name: Copy image to target account
        run: |
          SOURCE_IMAGE="${{ env.SOURCE_ECR }}/sre-devops/${{ inputs.application }}:${{ inputs.version }}"
          TARGET_IMAGE="${{ env.TARGET_ECR }}/sre-devops/${{ inputs.application }}:${{ inputs.version }}"
          
          crane copy $SOURCE_IMAGE $TARGET_IMAGE
          
          # Verify digest matches
          TARGET_DIGEST=$(crane digest $TARGET_IMAGE)
          if [[ "$TARGET_DIGEST" != "${{ needs.validate.outputs.image-digest }}" ]]; then
            echo "ERROR: Image digest mismatch after copy!"
            exit 1
          fi

  record-promotion:
    needs: [validate, replicate-image]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Record promotion
        run: |
          DATE=$(date +%Y-%m-%d)
          mkdir -p promotions/$DATE
          
          cat > promotions/$DATE/${{ inputs.application }}-${{ inputs.version }}-${{ inputs.target-account }}.json << EOF
          {
            "application": "${{ inputs.application }}",
            "version": "${{ inputs.version }}",
            "sourceAccount": "${{ inputs.source-account }}",
            "targetAccount": "${{ inputs.target-account }}",
            "promotedBy": "${{ github.actor }}",
            "promotedAt": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
            "workflowRunId": ${{ github.run_id }},
            "imageDigest": "${{ needs.validate.outputs.image-digest }}"
          }
          EOF
      
      - name: Upload promotion record to S3
        run: |
          aws s3 cp promotions/ s3://312826-riai-deployment-artifacts/promotions/ --recursive
```

### Phase 3: Deploy Pipeline (Central Repo)

```yaml
# 312826_ci-cd/.github/workflows/deploy/deploy-application.yml
name: Deploy Application

on:
  workflow_dispatch:
    inputs:
      application:
        description: 'Application to deploy'
        required: true
        type: choice
        options:
          - golden-fastapi-template
          - another-service
      version:
        description: 'Version to deploy'
        required: true
      environment:
        description: 'Target environment'
        required: true
        type: choice
        options:
          - devops11
          - devops15
          - dev01
          - staging01
          - prod01
      dry-run:
        description: 'Dry run (preview only)'
        required: false
        type: boolean
        default: false

permissions:
  id-token: write
  contents: write

jobs:
  prepare:
    runs-on: ubuntu-latest
    outputs:
      account-type: ${{ steps.env.outputs.account-type }}
      ecr-uri: ${{ steps.env.outputs.ecr-uri }}
      eks-cluster: ${{ steps.env.outputs.eks-cluster }}
    steps:
      - uses: actions/checkout@v4
      
      - name: Determine environment config
        id: env
        run: |
          # Read environment mapping
          case "${{ inputs.environment }}" in
            devops*)
              echo "account-type=sandbox" >> $GITHUB_OUTPUT
              ;;
            dev*)
              echo "account-type=dev" >> $GITHUB_OUTPUT
              ;;
            staging*)
              echo "account-type=staging" >> $GITHUB_OUTPUT
              ;;
            prod*)
              echo "account-type=production" >> $GITHUB_OUTPUT
              ;;
          esac
      
      - name: Download artifact manifest
        run: |
          aws s3 cp s3://312826-riai-deployment-artifacts/applications/${{ inputs.application }}/${{ inputs.version }}/ ./artifact/ --recursive
      
      - name: Extract manifests
        run: |
          tar -xzvf artifact/k8s-manifests.tar.gz -C ./artifact/

  deploy:
    needs: prepare
    runs-on: ubuntu-latest
    environment: ${{ inputs.environment }}
    steps:
      - uses: actions/checkout@v4
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.AWS_DEPLOY_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}
      
      - name: Configure kubectl
        run: |
          aws eks update-kubeconfig --name ${{ vars.EKS_CLUSTER_NAME }} --region ${{ vars.AWS_REGION }}
      
      - name: Download artifacts
        run: |
          aws s3 cp s3://312826-riai-deployment-artifacts/applications/${{ inputs.application }}/${{ inputs.version }}/ ./artifact/ --recursive
          tar -xzvf artifact/k8s-manifests.tar.gz -C ./artifact/
      
      - name: Load environment config
        run: |
          # Load application config
          APP_CONFIG="deployments/applications/${{ inputs.application }}/config.yaml"
          ENV_CONFIG="deployments/applications/${{ inputs.application }}/environments/${{ needs.prepare.outputs.account-type }}.yaml"
          
          # Merge configs
          yq eval-all 'select(fileIndex == 0) * select(fileIndex == 1)' $APP_CONFIG $ENV_CONFIG > merged-config.yaml
      
      - name: Render manifests with kustomize
        run: |
          # Update image reference
          ECR_URI="${{ vars.AWS_ACCOUNT_ID }}.dkr.ecr.${{ vars.AWS_REGION }}.amazonaws.com"
          IMAGE_REF="${ECR_URI}/sre-devops/${{ inputs.application }}:${{ inputs.version }}"
          
          cd artifact/k8s
          kustomize edit set image ${{ inputs.application }}=${IMAGE_REF}
          
          # Apply environment-specific patches if any
          if [ -f "overlays/${{ needs.prepare.outputs.account-type }}/kustomization.yaml" ]; then
            kustomize build overlays/${{ needs.prepare.outputs.account-type }} > ../rendered-manifests.yaml
          else
            kustomize build . > ../rendered-manifests.yaml
          fi
      
      - name: Apply manifests
        run: |
          if [ "${{ inputs.dry-run }}" == "true" ]; then
            kubectl apply -f artifact/rendered-manifests.yaml --dry-run=server
          else
            kubectl apply -f artifact/rendered-manifests.yaml
            
            # Wait for rollout
            kubectl rollout status deployment/${{ inputs.application }} -n ${{ env.K8S_NAMESPACE }} --timeout=300s
          fi

  # Separate job for state update (runs after successful deployment)
  update-state:
    name: Update Deployment State
    runs-on: ubuntu-latest
    needs: deploy
    if: always() && needs.deploy.result == 'success' && inputs.dry-run == false
    environment: ${{ inputs.environment }}
    
    steps:
      - name: Configure AWS credentials (Master account for S3)
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::${{ vars.AWS_MASTER_ACCOUNT_ID }}:role/github-actions-s3-write
          aws-region: ${{ vars.AWS_MASTER_REGION }}

      - name: Save deployment state to S3
        run: |
          ENV="${{ inputs.environment }}"
          APP="${{ inputs.application }}"
          VERSION="${{ inputs.version }}"
          TIMESTAMP=$(date -u +%Y-%m-%dT%H:%M:%SZ)
          DATE=$(date +%Y-%m-%d)
          
          # Create deployment record
          cat > deployment-record.json << EOF
          {
            "deployment": {
              "application": "${APP}",
              "version": "${VERSION}",
              "environment": "${ENV}",
              "namespace": "${{ env.K8S_NAMESPACE }}"
            },
            "metadata": {
              "deployedBy": "${{ github.actor }}",
              "deployedAt": "${TIMESTAMP}",
              "workflowRunId": ${{ github.run_id }},
              "workflowRunUrl": "${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}"
            }
          }
          EOF
          
          echo "Deployment record:"
          cat deployment-record.json | jq .
          
          # Save to history (for audit trail)
          aws s3 cp deployment-record.json \
            "s3://${{ env.S3_ARTIFACT_BUCKET }}/deployments/${DATE}/${APP}-${ENV}-${TIMESTAMP}.json"
          
          # Save as current state (for quick lookup and rollback)
          aws s3 cp deployment-record.json \
            "s3://${{ env.S3_ARTIFACT_BUCKET }}/state/${ENV}/${APP}/current.json"
          
          # Also save versioned state for rollback history
          aws s3 cp deployment-record.json \
            "s3://${{ env.S3_ARTIFACT_BUCKET }}/state/${ENV}/${APP}/${VERSION}.json"
          
          echo "✅ Deployment state saved to S3"
```

---

## Implementation Guide

### Step 1: Create S3 Artifact Bucket

```bash
# Using Terraform (add to 312826_Infrastructure)
resource "aws_s3_bucket" "deployment_artifacts" {
  bucket = "312826-riai-deployment-artifacts"
  
  tags = {
    Purpose = "Build-once-deploy-many artifact storage"
    Team    = "sre-devops"
  }
}

resource "aws_s3_bucket_versioning" "deployment_artifacts" {
  bucket = aws_s3_bucket.deployment_artifacts.id
  versioning_configuration {
    status = "Enabled"
  }
}

# Cross-account access policy
resource "aws_s3_bucket_policy" "deployment_artifacts" {
  bucket = aws_s3_bucket.deployment_artifacts.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AllowCrossAccountRead"
        Effect    = "Allow"
        Principal = { AWS = [
          "arn:aws:iam::${var.sandbox_account_id}:root",
          "arn:aws:iam::${var.staging_account_id}:root",
          "arn:aws:iam::${var.production_account_id}:root"
        ]}
        Action    = ["s3:GetObject", "s3:ListBucket"]
        Resource  = [
          aws_s3_bucket.deployment_artifacts.arn,
          "${aws_s3_bucket.deployment_artifacts.arn}/*"
        ]
      }
    ]
  })
}
```

### Step 2: Set Up IAM Roles for Image Replication

Each account needs roles for:
1. **ECR Read** (source account) - Used during promotion to pull images
2. **ECR Push** (target account) - Used during promotion to push images
3. **Deploy** (all accounts) - Used during deployment

```hcl
# In each target account
resource "aws_iam_role" "github_actions_ecr_push" {
  name = "github-actions-ecr-push"
  
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = { Federated = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:oidc-provider/token.actions.githubusercontent.com" }
      Action = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        }
        StringLike = {
          "token.actions.githubusercontent.com:sub" = "repo:Accenture-NEU/312826_ci-cd:*"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "ecr_push" {
  name = "ecr-push"
  role = aws_iam_role.github_actions_ecr_push.id
  
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ecr:GetAuthorizationToken",
          "ecr:BatchCheckLayerAvailability",
          "ecr:PutImage",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload"
        ]
        Resource = "*"
      }
    ]
  })
}
```

### Step 3: Migrate Application Repos to Build-Only

Modify existing application repo workflows to:
1. Remove deployment steps
2. Add artifact packaging
3. Upload to S3 artifact bucket

### Step 4: Create Central Deployment Workflows

Add the promotion and deployment workflows to `312826_ci-cd`.

### Step 5: Set Up Deployment State Tracking

Create the `deployments/` directory structure in `312826_ci-cd`.

---

## Rollback Strategy

### Quick Rollback (Same Account)

For rollbacks within the same account, simply redeploy a previous version:

```yaml
# 312826_ci-cd/.github/workflows/rollback.yml
name: Emergency Rollback

on:
  workflow_dispatch:
    inputs:
      application:
        description: 'Application to rollback'
        required: true
      environment:
        description: 'Environment'
        required: true
      target-version:
        description: 'Version to rollback to (empty = previous)'
        required: false

env:
  S3_ARTIFACT_BUCKET: 312826-riai-deployment-artifacts

jobs:
  determine-version:
    name: Determine Rollback Version
    runs-on: ubuntu-latest
    environment: ${{ inputs.environment }}
    outputs:
      current-version: ${{ steps.versions.outputs.current }}
      rollback-version: ${{ steps.versions.outputs.rollback }}
    
    steps:
      - name: Configure AWS credentials (Master account for S3)
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::${{ vars.AWS_MASTER_ACCOUNT_ID }}:role/github-actions-s3-read
          aws-region: ${{ vars.AWS_MASTER_REGION }}

      - name: Determine versions from S3
        id: versions
        run: |
          APP="${{ inputs.application }}"
          ENV="${{ inputs.environment }}"
          STATE_PATH="s3://${{ env.S3_ARTIFACT_BUCKET }}/state/${ENV}/${APP}"
          
          # Get current version from S3
          echo "Fetching current state from: ${STATE_PATH}/current.json"
          
          if aws s3 cp "${STATE_PATH}/current.json" current-state.json 2>/dev/null; then
            CURRENT=$(jq -r '.deployment.version' current-state.json)
            echo "current=${CURRENT}" >> $GITHUB_OUTPUT
            echo "Current version: ${CURRENT}"
          else
            echo "::error::No deployment state found for ${APP} in ${ENV}"
            exit 1
          fi
          
          # Determine rollback version
          if [ -n "${{ inputs.target-version }}" ]; then
            ROLLBACK="${{ inputs.target-version }}"
          else
            # List all versioned state files, find second most recent
            VERSIONS=$(aws s3 ls "${STATE_PATH}/" | grep -E '\.json$' | grep -v 'current.json' | sort -r | head -2)
            ROLLBACK=$(echo "$VERSIONS" | tail -1 | awk '{print $4}' | sed 's/.json$//')
          fi
          
          echo "rollback=${ROLLBACK}" >> $GITHUB_OUTPUT
          echo "Rollback version: ${ROLLBACK}"

  rollback:
    name: Execute Rollback
    needs: determine-version
    uses: ./.github/workflows/deploy-application.yml
    with:
      application: ${{ inputs.application }}
      version: ${{ needs.determine-version.outputs.rollback-version }}
      environment: ${{ inputs.environment }}
      dry-run: false
    secrets: inherit
```

### Rollback Audit

All deployments are tracked in:
1. **S3 state files** at `s3://312826-riai-deployment-artifacts/state/<env>/<app>/`
2. **S3 deployment history** at `s3://312826-riai-deployment-artifacts/deployments/<date>/`
3. **S3 promotion records** at `s3://312826-riai-deployment-artifacts/promotions/<date>/`
4. **GitHub Actions workflow runs**

---

## Security Considerations

### Principle of Least Privilege

| Actor | Can Do | Cannot Do |
|-------|--------|-----------|
| Application Repo Workflow | Push to DEV ECR, Upload to S3 | Deploy, Cross-account ECR |
| CI-CD Repo - Promote Workflow | Copy images between accounts | Deploy to Kubernetes |
| CI-CD Repo - Deploy Workflow | Deploy to specific environment | Cross-account image copy |

### Required Approvals

| Action | Environments | Approvals Required |
|--------|--------------|-------------------|
| Deploy | devops*, dev01 | None |
| Deploy | staging01 | 1 reviewer |
| Deploy | prod01 | 2 reviewers |
| Promote to Production | production account | 2 reviewers |

### Audit Trail

Every action is traceable:
- **Build**: GitHub Actions workflow run → Artifact manifest in S3
- **Promotion**: GitHub Actions workflow run → Promotion record in S3
- **Deployment**: GitHub Actions workflow run → Deployment state in S3

---

## Migration Path

### Phase 1: Infrastructure Setup (Week 1-2)
- [ ] Create S3 artifact bucket with versioning
- [ ] Set up cross-account S3 access policies
- [ ] Create ECR repositories in all accounts (if not existing)
- [ ] Set up IAM roles for image replication

### Phase 2: Build Migration (Week 3-4)
- [ ] Create artifact packaging template workflow
- [ ] Migrate one pilot application (golden-fastapi-template)
- [ ] Test artifact upload and manifest creation
- [ ] Document the process

### Phase 3: Deployment Workflows (Week 5-6)
- [ ] Implement promote-artifact workflow
- [ ] Implement deploy-application workflow
- [ ] Implement rollback workflow
- [ ] Test end-to-end flow for pilot app

### Phase 4: Rollout (Week 7+)
- [ ] Migrate remaining applications
- [ ] Train teams on new workflow
- [ ] Decommission old deployment paths
- [ ] Monitor and iterate

---

## Summary

This strategy implements build-once-deploy-many by:

1. **Building once** in application repos → DEV account ECR + S3 artifacts
2. **Promoting images** via replication to each account's ECR (no cross-account runtime access)
3. **Deploying centrally** from 312826_ci-cd with full visibility and control
4. **Tracking state** in Git for audit and rollback capabilities

All without GitOps tools, while maintaining security, traceability, and operational simplicity.
