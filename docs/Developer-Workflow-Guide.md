# Developer Workflow Guide

This guide documents the end-to-end workflows for common development, testing, and release scenarios using the CI/CD pipelines.

> **Last Updated:** March 2026

---

## Table of Contents

- [Quick Reference](#quick-reference)
- [Environment Overview](#environment-overview)
- [Workflow Scenarios](#workflow-scenarios)
  - [1. Feature Development in Sandbox](#1-feature-development-in-sandbox)
  - [2. PR Integration Testing](#2-pr-integration-testing)
  - [3. Merged PR to Development](#3-merged-pr-to-development)
  - [4. Demo Environment Deployment](#4-demo-environment-deployment)
  - [5. Release Candidate Validation](#5-release-candidate-validation)
  - [6. Production Release](#6-production-release)
  - [7. Hotfix Workflow](#7-hotfix-workflow)
- [Workflow Diagrams](#workflow-diagrams)
- [Troubleshooting](#troubleshooting)

---

## Quick Reference

| Scenario | Trigger | Environment | Approval | Auto/Manual |
|----------|---------|-------------|----------|-------------|
| Feature testing | Manual (`Build and Deploy`) | `devops17`, `devops18` | None | Manual |
| PR integration | Auto (on PR) | `test01` | None | Auto |
| Merged to `dev` | Auto (on merge) | `dev01` | None | Auto |
| Demo deployment | Manual (`Build and Deploy`) | `demo01` | 1 reviewer | Manual |
| UAT/Perf release | Manual (`Build and Deploy`) | `uat01`, `perf01` | 1 reviewer | Manual |
| Production release | Manual (`Build and Deploy`) | `prod01` | 2 reviewers | Manual |
| Hotfix | Manual (`Build and Deploy`) | `uat01` → `prod01` | Per env | Manual |

---

## Environment Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           ENVIRONMENT TIERS                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  SANDBOX (787673060237)          DEVELOPMENT (952787156724)                 │
│  ├── devops11  🧪 Personal       ├── dev01   🔧 Active development         │
│  ├── devops17  🧪 Marketplace    └── test01  🧪 Integration testing        │
│  └── devops18  🧪 Automation                                                │
│                                                                             │
│  STAGING (219024422597)          PRODUCTION (405226342779)                  │
│  ├── demo01   🎭 Customer demos  └── prod01  🚀 Production                 │
│  ├── uat01    ✅ User acceptance                                           │
│  ├── perf01   📊 Performance                                               │
│  └── sec01    🔒 Security scans                                            │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Infrastructure Types:**
- `sandbox` → `dev` (APP_ENVIRONMENT)
- `development` → `dev` (APP_ENVIRONMENT)
- `test` → `staging` (APP_ENVIRONMENT)
- `performance` → `staging` (APP_ENVIRONMENT)
- `production` → `prod` (APP_ENVIRONMENT)

---

## Workflow Scenarios

### 1. Feature Development in Sandbox

**Scenario:** A developer wants to test their feature branch `feature/new-auth-flow` in `devops17` before creating a PR.

**Prerequisites:**
- Feature branch pushed to GitHub
- Application registered in `312826_ci-cd/deployments/applications/`

#### Step-by-Step

1. **Navigate to CI/CD Repository**
   - Go to `Accenture-NEU/312826_ci-cd`
   - Click **Actions** → **Build and Deploy**

2. **Trigger Workflow**
   - Click **Run workflow**
   - Fill in the parameters:
     | Parameter | Value |
     |-----------|-------|
     | `application` | `golden-fastapi-template` |
     | `repository` | `312826_architecture_blueprints` |
     | `ref` | `feature/new-auth-flow` |
     | `environment` | `devops17` |
     | `version-override` | *(leave empty for auto)* |
     | `skip-build` | `false` |
     | `skip-promotion` | `false` |
     | `dry-run` | `false` *(use true to preview)* |

3. **Monitor Progress**
   - The workflow will:
     1. ✅ Validate environment configuration
     2. 🔨 Trigger build in the app repository
     3. ⏳ Wait for build completion (~5-10 min)
     4. 🚀 Deploy to `devops17` EKS cluster

4. **Access Application**
   - Once deployed: `https://devops17.riai-le.accenture.com`

#### Sequence Diagram

```
Developer                CI/CD Repo                App Repo               AWS (Sandbox)
    │                        │                        │                        │
    │──Run Build & Deploy───▶│                        │                        │
    │                        │──workflow_dispatch────▶│                        │
    │                        │                        │──Build & Push ────────▶│ (ECR)
    │                        │                        │──Publish artifacts────▶│ (S3)
    │                        │◀──Build complete───────│                        │
    │                        │──kubectl apply────────────────────────────────▶│ (EKS)
    │◀──Deployed─────────────│                        │                        │
    │                        │                        │                        │
```

---

### 2. PR Integration Testing

**Scenario:** A developer opens a PR against `dev` branch and wants deployment to `test01` for integration testing.

**Prerequisites:**
- PR opened from feature branch to `dev`
- Application build workflow has PR trigger configured

#### Current Process (Manual Trigger)

> **Note:** Auto-deploy on PR is planned but requires org-level token configuration. 
> Until then, use this manual process:

1. **Open PR** → Build runs automatically in app repo
2. **Get version from build summary** → Look for output like `Version: sha-abc1234`
3. **Trigger deploy manually:**
   - Go to `312826_ci-cd` → **Actions** → **Deploy Application**
   - Fill in parameters:
   
   | Parameter | Value |
   |-----------|-------|
   | `application` | `golden-fastapi-template` |
   | `version` | `sha-abc1234` *(from build output)* |
   | `environment` | `test01` |

4. **Verify at** `https://test01.riai-le.accenture.com`

#### App Repository Configuration

Your app's `.github/workflows/build.yml` should include:

```yaml
on:
  pull_request:
    branches: [dev]
    paths-ignore: ['**.md', 'docs/**']

  # ... rest of build config
```

#### Current Flow (Until Auto-Deploy Enabled)

```
Developer            GitHub               App Repo CI            CI/CD Repo          test01
    │                   │                      │                      │                 │
    │──Open PR─────────▶│                      │                      │                 │
    │                   │──trigger────────────▶│                      │                 │
    │                   │                      │──Build image─────────│───────────────▶│
    │                   │                      │──Publish to S3───────│───────────────▶│
    │◀──Build complete + version───────────────│                      │                 │
    │                   │                      │                      │                 │
    │──Manual: Deploy Application─────────────────────────────────────▶│                │
    │                   │                      │                      │──Deploy───────▶│
    │◀──Deployed to test01────────────────────────────────────────────│                 │
```

#### Future: Auto-Deploy (Planned)

Once `CROSS_REPO_TOKEN` is configured at the organization level, PRs will automatically trigger deployment to `test01` after successful build.

---

### 3. Merged PR to Development

**Scenario:** A PR is merged to `dev` branch and should deploy to `dev01`.

**Prerequisites:**
- PR approved and merged
- Build completed successfully

#### Current Process (Manual Trigger)

> **Note:** Auto-deploy on merge is planned but requires org-level token configuration.
> Until then, use this manual process:

1. **Merge PR** → Build runs automatically on `dev` branch
2. **Get version from build summary** → Look for output like `Version: sha-def5678`
3. **Trigger deploy manually:**
   - Go to `312826_ci-cd` → **Actions** → **Deploy Application**
   - Fill in parameters:
   
   | Parameter | Value |
   |-----------|-------|
   | `application` | `golden-fastapi-template` |
   | `version` | `sha-def5678` *(from build output)* |
   | `environment` | `dev01` |

4. **Verify at** `https://dev01.riai-le.accenture.com`

#### Expected Configuration

The app repo's build workflow responds to pushes:

```yaml
on:
  push:
    branches: [dev]
    tags: ['v*']
```

#### Version Tagging

- **Branch builds:** `sha-abc1234`, `branch-dev`, `dev-latest`
- **Tag builds:** `v1.2.3`

#### Current Flow (Until Auto-Deploy Enabled)

```
Developer          GitHub              Build Workflow         CI/CD Repo         dev01
    │                 │                      │                     │               │
    │──Merge PR──────▶│                      │                     │               │
    │                 │──push event─────────▶│                     │               │
    │                 │                      │──Build image────────│──────────────▶│
    │                 │                      │──Publish to S3──────│──────────────▶│
    │◀──Build complete + version─────────────│                     │               │
    │                 │                      │                     │               │
    │──Manual: Deploy Application────────────────────────────────▶│               │
    │                 │                      │                     │──Deploy──────▶│
    │◀──Deployed to dev01─────────────────────────────────────────│               │
```

#### Future: Auto-Deploy (Planned)

Once `CROSS_REPO_TOKEN` is configured at the organization level, merges to `dev` will automatically trigger deployment to `dev01`.

---

### 4. Demo Environment Deployment

**Scenario:** A sales manager needs to deploy the latest `dev` branch to `demo01` for a customer demo.

**Prerequisites:**
- `demo01` GitHub Environment configured with required reviewer(s)
- User has permission to trigger workflows

#### Step-by-Step

1. **Navigate to CI/CD Repository**
   - Go to `Accenture-NEU/312826_ci-cd` → **Actions** → **Build and Deploy**

2. **Trigger Workflow**
   | Parameter | Value |
   |-----------|-------|
   | `application` | `golden-fastapi-template` |
   | `repository` | `312826_architecture_blueprints` |
   | `ref` | `dev` |
   | `environment` | `demo01` |

3. **Approve Deployment**
   - Workflow pauses at the deployment step
   - Required reviewer receives notification
   - Reviewer approves the deployment

4. **Demo Ready**
   - Application available at `https://demo01.riai-le.accenture.com`

#### Timeline

```
Sales Manager       CI/CD                Reviewer              demo01
     │                 │                     │                    │
     │──Build & Deploy▶│                     │                    │
     │                 │──Builds image────────────────────────────▶│
     │                 │──Awaiting approval─▶│                    │
     │                 │◀──Approved──────────│                    │
     │                 │──kubectl apply──────────────────────────▶│
     │◀──Ready─────────│                     │                    │
```

---

### 5. Release Candidate Validation

**Scenario:** A release manager creates tag `v1.0.0` and deploys to `uat01` and `perf01` for validation.

**Prerequisites:**
- All features merged to `main` branch
- Ready for release candidate testing

#### Step-by-Step

1. **Create Release Tag**
   ```bash
   git checkout main
   git pull origin main
   git tag v1.0.0
   git push origin v1.0.0
   ```

2. **Build is Triggered Automatically**
   - Tags matching `v*` trigger the build workflow
   - Image tagged as `v1.0.0` is pushed to ECR
   - Artifacts published to S3

3. **Deploy to UAT**
   - Go to **Actions** → **Build and Deploy**
   | Parameter | Value |
   |-----------|-------|
   | `application` | `golden-fastapi-template` |
   | `repository` | `312826_architecture_blueprints` |
   | `ref` | `v1.0.0` |
   | `environment` | `uat01` |
   | `skip-build` | `true` *(image already built)* |

4. **UAT Testing**
   - QA team tests at `https://uat01.riai-le.accenture.com`

5. **Deploy to Performance**
   - Run **Build and Deploy** again with `environment: perf01`
   - Run performance tests

6. **Validation Complete**
   - Document test results
   - Proceed to production when approved

#### Multi-Environment Flow

```
Release Manager    v1.0.0 Tag          uat01              perf01
      │                │                  │                  │
      │──Create tag───▶│                  │                  │
      │                │──Build triggers──│                  │
      │──Deploy uat01─────────────────────▶│                 │
      │                │                  │──QA testing      │
      │◀──UAT passed───│                  │                  │
      │──Deploy perf01────────────────────────────────────▶│
      │                │                  │                 │──Perf tests
      │◀──Perf passed──│                  │                  │
```

---

### 6. Production Release

**Scenario:** Release manager promotes validated `v1.0.0` to production.

**Prerequisites:**
- ✅ UAT testing complete
- ✅ Performance testing complete
- ✅ Release approval obtained
- ✅ Two reviewers assigned to `prod01` environment

#### Step-by-Step

1. **Initiate Production Deploy**
   - Go to **Actions** → **Build and Deploy**
   | Parameter | Value |
   |-----------|-------|
   | `application` | `golden-fastapi-template` |
   | `repository` | `312826_architecture_blueprints` |
   | `ref` | `v1.0.0` |
   | `environment` | `prod01` |
   | `skip-build` | `true` |

2. **Promotion Step**
   - Image is promoted from Staging ECR → Production ECR
   - Digest verification ensures integrity

3. **Approval Gate**
   - Workflow pauses for **mandatory approval**
   - Both reviewers from `@platform-team` and `@tech-leads` must approve
   - 5-minute wait timer (recommended)

4. **Deployment Executes**
   - Kubernetes manifests applied to production cluster
   - Health checks verify deployment success

5. **Post-Deployment**
   - Monitor metrics and logs
   - Verify production health

#### Production Safeguards

| Safeguard | Description |
|-----------|-------------|
| **Dual Approval** | Requires 2 reviewers from designated teams |
| **Wait Timer** | 5-minute delay to allow last-minute cancellation |
| **Self-Review Block** | Requester cannot be a reviewer |
| **Image Verification** | SHA256 digest comparison before deploy |
| **State Tracking** | All deployments logged to S3 for audit |

#### Flow Diagram

```
Release Mgr         Reviewer 1         Reviewer 2         Production
     │                  │                  │                  │
     │──Deploy prod01───│                  │                  │
     │                  │◀──Approval request                  │
     │                  │──Approve─────────│                  │
     │                  │                  │◀──Approval request
     │                  │                  │──Approve         │
     │                  │                  │    │             │
     │                  │                  │    │──5min wait──│
     │                  │                  │    │             │
     │                  │                  │    │──Deploy────▶│
     │◀──Production deployed──────────────────────────────────│
```

---

### 7. Hotfix Workflow

**Scenario:** A critical bug is found in production. Developer creates hotfix `v1.0.1` that must go through `uat01` and `perf01` before production.

**Prerequisites:**
- Critical bug identified in production
- Hotfix branch created from `main` or the release tag

#### Step-by-Step

1. **Create Hotfix Branch**
   ```bash
   git checkout v1.0.0  # or main
   git checkout -b hotfix/critical-bug-fix
   
   # Make fixes
   git commit -m "fix: critical bug ABC-123"
   git push origin hotfix/critical-bug-fix
   ```

2. **PR and Merge to Main**
   ```bash
   # Create PR: hotfix/critical-bug-fix → main
   # Get expedited review
   # Merge when approved
   ```

3. **Create Hotfix Tag**
   ```bash
   git checkout main
   git pull origin main
   git tag v1.0.1
   git push origin v1.0.1
   ```
   - This triggers the build automatically

4. **Validate in UAT**
   - Deploy `v1.0.1` to `uat01`
   - Verify the fix works
   - Run smoke tests

5. **Validate in Performance** (if time permits)
   - Deploy `v1.0.1` to `perf01`
   - Ensure no performance regression

6. **Emergency Production Deploy**
   - Deploy `v1.0.1` to `prod01`
   - Get expedited dual approval
   - Monitor post-deployment

#### Expedited Flow

```
Developer         Main Branch        uat01        prod01
    │                 │                │            │
    │──Hotfix PR─────▶│                │            │
    │◀──Merged + v1.0.1                │            │
    │                 │                │            │
    │──Deploy uat01───────────────────▶│            │
    │◀──Verified──────────────────────│            │
    │                 │                │            │
    │──Deploy prod01──────────────────────────────▶│
    │◀──Fixed in prod──────────────────────────────│
```

#### Hotfix Checklist

- [ ] Bug documented in issue tracker
- [ ] Root cause identified
- [ ] Fix tested locally
- [ ] PR approved by tech lead
- [ ] UAT validation complete
- [ ] Performance validation (if critical path)
- [ ] Dual approval for production
- [ ] Post-fix monitoring active
- [ ] Retrospective scheduled

---

## Workflow Diagrams

### Complete CI/CD Flow

```
                    ┌─────────────────────────────────────────────────────────────┐
                    │                    APPLICATION REPOSITORY                     │
                    │  ┌─────────┐    ┌─────────┐    ┌─────────────────────┐       │
                    │  │ Feature │───▶│   PR    │───▶│ Merge to dev/main   │       │
                    │  │ Branch  │    │ Review  │    │                     │       │
                    │  └─────────┘    └─────────┘    └──────────┬──────────┘       │
                    └──────────────────────────────────────────│───────────────────┘
                                                               │
                                                               ▼
                    ┌─────────────────────────────────────────────────────────────┐
                    │                    BUILD WORKFLOW                            │
                    │  ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐  │
                    │  │  Lint   │───▶│  Test   │───▶│  Build  │───▶│  Push   │  │
                    │  │         │    │         │    │ Docker  │    │  ECR    │  │
                    │  └─────────┘    └─────────┘    └─────────┘    └─────────┘  │
                    │                                                    │        │
                    │                                              ┌─────▼─────┐  │
                    │                                              │ Publish   │  │
                    │                                              │ to S3     │  │
                    │                                              └───────────┘  │
                    └─────────────────────────────────────────────────────────────┘
                                                               │
                                                               ▼
                    ┌─────────────────────────────────────────────────────────────┐
                    │                    DEPLOY WORKFLOW (CI-CD Repo)              │
          ┌─────────┤  ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐  │
          │         │  │Validate │───▶│ Promote │───▶│ Prepare │───▶│ Deploy  │  │
          │         │  │ Config  │    │  (ECR)  │    │ Manifests│   │  to K8s │  │
          │         │  └─────────┘    └─────────┘    └─────────┘    └────┬────┘  │
          │         └───────────────────────────────────────────────────│────────┘
          │                                                              │
          ▼                                                              ▼
    ┌───────────┐                                               ┌───────────────────┐
    │ Manual    │                                               │   ENVIRONMENTS    │
    │ Trigger   │                                               │                   │
    │ (Actions) │                                               │  sandbox: devops* │
    └───────────┘                                               │  dev: dev01       │
                                                                │  staging: demo01, │
                                                                │    uat01, perf01  │
                                                                │  prod: prod01     │
                                                                └───────────────────┘
```

### Artifact Flow

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           ARTIFACT FLOW                                          │
│                                                                                  │
│  BUILD               MASTER ACCOUNT (S3)           TARGET ACCOUNT (ECR)         │
│    │                       │                              │                      │
│    │──Docker image────────▶│ (Dev ECR)                   │                      │
│    │──k8s-manifests.tar.gz▶│ s3://artifacts/$app/$ver/   │                      │
│    │──artifact-manifest.json▶│                           │                      │
│    │                       │                              │                      │
│                            │                              │                      │
│  PROMOTE                   │                              │                      │
│    │◀──Pull image──────────│                              │                      │
│    │──────────────────────────Push image─────────────────▶│                      │
│    │                       │                              │                      │
│                            │                              │                      │
│  DEPLOY                    │                              │                      │
│    │◀──Download manifests──│                              │                      │
│    │◀──Resolve placeholders│ (SSM, Secrets)              │                      │
│    │──────────────────────────kubectl apply ─────────────▶│ (EKS)               │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## Troubleshooting

### Common Issues

#### Build Not Found

**Error:** `Could not find a build workflow to trigger`

**Solution:** Ensure the app repo has one of these workflow files:
- `.github/workflows/build.yml`
- `.github/workflows/build-only.yml`
- `.github/workflows/ci.yml`

#### Artifact Not Found

**Error:** `Artifact not found for version sha-abc1234`

**Causes:**
- Build failed or was cancelled
- Version string mismatch
- S3 upload failed

**Solution:**
1. Check the build workflow logs in the app repository
2. Verify the LATEST marker: `aws s3 cat s3://312826-riai-deployment-artifacts/applications/$APP/LATEST`
3. Re-run the build

#### Environment Not Configured

**Error:** `AWS_ACCOUNT_ID not configured for environment 'xyz'`

**Solution:**
1. Create GitHub Environment `xyz` in the CI/CD repo
2. Add required variables:
   - `AWS_ACCOUNT_ID`
   - `AWS_REGION`
   - `ENVIRONMENT_TYPE`

#### Promotion Failed

**Error:** `Image digest mismatch after promotion`

**Cause:** Race condition or network issue during push

**Solution:** Re-run the workflow - promotion is idempotent

#### Approval Stuck

**Issue:** Deployment waiting for approval indefinitely

**Solution:**
1. Check if required reviewers are assigned to the GitHub Environment
2. Verify the reviewer has access to the repository
3. Contact the designated reviewers directly

---

## Related Documentation

- [CI-CD Environments](./CI-CD%20Environments.md) - Full environment details
- [CI-CD Strategy](./CI-CD%20Strategy.md) - Architecture overview
- [Build-Once-Deploy-Many Strategy](./Build-Once-Deploy-Many-Strategy.md) - BODM pattern
- [Rollback Procedures](./rollback-procedures.md) - Emergency rollback guide

---

## Appendix: Workflow Files

| Workflow | Purpose | Location |
|----------|---------|----------|
| `build-and-deploy.yml` | Orchestrate full build→deploy | `312826_ci-cd` |
| `deploy-application.yml` | Deploy to single environment | `312826_ci-cd` |
| `promote-artifact.yml` | Cross-account ECR promotion | `312826_ci-cd` |
| `rollback.yml` | Emergency rollback | `312826_ci-cd` |
| `trigger-build.yml` | Manual build trigger | `312826_ci-cd` |
| `py-build-publish.yml` | Reusable Python build | `312826_ci-cd` |
| `py-build.yml` | App build template | App repos |
