# CI/CD Pipeline Documentation

This document describes how to set up the GitHub Actions CI/CD pipeline for building, pushing to ECR, and deploying to Kubernetes.

## Architecture Overview

```
┌─────────────────────────────────┐     ┌─────────────────────────────────┐
│   312826_architecture-security  │     │      312826_Infrastructure      │
│          -poc (App Repo)        │     │        (Infra Repo)             │
├─────────────────────────────────┤     ├─────────────────────────────────┤
│                                 │     │                                 │
│  .github/workflows/             │     │  .github/actions/               │
│    build-deploy.yml ─────────────────►│    aws-oidc-auth/              │
│                                 │     │    docker-build-push-ecr/      │
│  src/                           │     │    k8s-deploy/                 │
│  tests/                         │     │    setup-eks-access/           │
│  k8s/                           │     │                                 │
│  Dockerfile                     │     │  .github/variables/            │
│                                 │     │    dev01.yml                   │
└─────────────────────────────────┘     │    devops03.yml                │
           │                            │                                 │
           │ Uses reusable actions      │  aws/iam-bootstrap/            │
           │ & OIDC authentication      │    (IAM role + trust policy)   │
           │                            │                                 │
           └────────────────────────────┴────────────────────────────────┘
                                                        │
                                                        ▼
                               ┌────────────────────────────────────────┐
                               │              AWS Account               │
                               ├────────────────────────────────────────┤
                               │  IAM Role: github-actions-deploy       │
                               │  Trust: Both repos via OIDC            │
                               │                                        │
                               │  ┌─────────┐  ┌─────────┐  ┌────────┐ │
                               │  │   ECR   │  │   EKS   │  │  SSM   │ │
                               │  └─────────┘  └─────────┘  └────────┘ │
                               └────────────────────────────────────────┘
```

## Prerequisites

### 1. IAM Bootstrap with Cross-Repo Access

The IAM bootstrap module in `312826_Infrastructure` must be configured to allow the application repository.

**Update your `terraform.tfvars`:**

```hcl
# Primary infrastructure repository
github_org  = "your-organization"
github_repo = "312826_Infrastructure"

# Allow application repositories to use this role
additional_repos = [
  {
    repo         = "312826_architecture-security-poc"
    environments = ["devops03", "devops11", "dev01", "prod01"]
    branches     = []
  }
]

# Ensure ECR access is enabled
enable_ecr_access = true
enable_eks_access = true
enable_ssm_access = true
```

**Apply the changes:**

```bash
cd aws/iam-bootstrap
tofu init
tofu plan
tofu apply
```

### 2. GitHub Environment Configuration

Each target environment must be configured in **both repositories** with matching names.

#### In GitHub Repository Settings > Environments:

1. Create environments: `devops03`, `devops11`, `dev01`, `prod01`
2. Configure environment variables for each:

| Variable | Example Value | Description |
|----------|---------------|-------------|
| `AWS_ACCOUNT_ID` | `952787156724` | AWS Account ID |
| `AWS_REGION` | `us-east-1` | AWS Region |
| `AWS_ACCOUNT_NAME` | `ENGINEERING` | Account name for variable lookup |

3. For production environments, add protection rules:
   - Required reviewers
   - Environment secrets for sensitive values

### 3. Verify OIDC Trust

After updating IAM bootstrap, verify the trust policy includes both repositories:

```bash
aws iam get-role --role-name github-actions-deploy \
  --query 'Role.AssumeRolePolicyDocument' | jq .
```

Expected trust subjects should include:
- `repo:your-org/312826_Infrastructure:*`
- `repo:your-org/312826_architecture-security-poc:environment:devops03`
- (etc. for each allowed environment)

## Workflow Triggers

The `build-deploy.yml` workflow triggers on:

| Event | Branch | Action |
|-------|--------|--------|
| Push | `main` | Build + Deploy to `devops03` |
| Push | `develop` | Build only (no deploy) to `devops11` |
| Pull Request | any | Test + Build (no push) |
| Manual | (selected) | Build + optional Deploy |

## Deployment Stages

### Stage 1: Test & Lint

```yaml
- Checkout code
- Set up Python 3.11
- Install dependencies
- Run ruff linting
- Run mypy type checking
- Run pytest with 80% coverage gate
```

### Stage 2: Build & Push to ECR

```yaml
- Checkout app repository
- Checkout infrastructure repository (for actions)
- Configure AWS credentials via OIDC
- Build Docker image with multi-stage Dockerfile
- Push to ECR with tags:
  - SHA-based: `sha-abc123def`
  - Branch: `main` or `develop`
  - Latest (main only): `latest`
```

### Stage 3: Deploy to Kubernetes

```yaml
- Configure AWS credentials via OIDC
- Setup EKS access (kubeconfig + IP whitelist)
- Apply Kubernetes manifests via kustomize
- Wait for rollout completion
- Remove runner IP from whitelist
```

## Using the Reusable Actions

### From Application Repository

```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    environment: devops03
    permissions:
      id-token: write
      contents: read
    
    steps:
      - uses: actions/checkout@v4
      
      # Checkout infrastructure repo to access actions
      - uses: actions/checkout@v4
        with:
          repository: your-org/312826_Infrastructure
          path: .infrastructure
          token: ${{ secrets.GITHUB_TOKEN }}
      
      # Authenticate with AWS
      - uses: ./.infrastructure/.github/actions/aws-oidc-auth
        with:
          aws-account-id: ${{ vars.AWS_ACCOUNT_ID }}
          aws-region: ${{ vars.AWS_REGION }}
      
      # Build and push Docker image
      - uses: ./.infrastructure/.github/actions/docker-build-push-ecr
        with:
          ecr-repository: my-app
          aws-region: ${{ vars.AWS_REGION }}
```

### Using the Reusable Workflow

Alternatively, use the complete reusable workflow:

```yaml
jobs:
  deploy:
    uses: your-org/312826_Infrastructure/.github/workflows/app-build-deploy.yml@main
    with:
      environment: devops03
      ecr-repository: golden-fastapi-template
      deploy: true
      k8s-namespace: golden-fastapi
    secrets: inherit
```

## Troubleshooting

### OIDC Authentication Fails

**Error:** `Not authorized to perform sts:AssumeRoleWithWebIdentity`

**Solution:**
1. Verify the repository is listed in `additional_repos` in IAM bootstrap
2. Ensure environment name matches exactly (case-sensitive)
3. Re-apply IAM bootstrap module

### ECR Push Fails

**Error:** `no basic auth credentials`

**Solution:**
1. Verify `enable_ecr_access = true` in IAM bootstrap
2. Check ECR repository exists or `create-repository: true` is set
3. Verify IAM role has ECR permissions

### EKS Access Denied

**Error:** `error: You must be logged in to the server (Unauthorized)`

**Solution:**
1. Verify EKS cluster allows the IAM role in `aws-auth` ConfigMap
2. Check SSM parameters exist: `/${environment}/riai/eks/cluster_name`
3. Ensure runner IP whitelist succeeded

### Workflow Can't Access Infrastructure Repo

**Error:** `Repository not found`

**Solution:**
1. For same-organization repos: `secrets.GITHUB_TOKEN` should work
2. For cross-organization: Create a PAT with `repo` scope
3. Add PAT as repository secret: `INFRA_REPO_TOKEN`

## Security Considerations

1. **Least Privilege**: Each environment only allows specific repositories
2. **Environment Protection**: Production environments require approvals
3. **OIDC**: No long-lived credentials stored in GitHub
4. **IP Whitelisting**: Runner IPs are temporarily added and removed
5. **Image Scanning**: ECR scans images on push
6. **Coverage Gate**: Tests must pass with 80% coverage

## Extending for New Applications

1. Add repository to `additional_repos` in IAM bootstrap
2. Create GitHub environments with required variables
3. Copy `.github/workflows/build-deploy.yml` as template
4. Customize ECR repository name and K8s manifests
5. Verify workflow can authenticate and deploy
