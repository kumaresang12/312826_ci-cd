# GitHub Environments Configuration

This document describes how to configure GitHub Environments and repository variables for the CI/CD workflows.

## Overview

The deployment workflows use **GitHub Environments** as the source of truth for AWS account configuration. Many values are **automatically derived** from the environment name and account ID, minimizing configuration overhead.

## Repository Variables (Global)

These variables are defined at the **repository level** and are available to all workflows:

| Variable | Description | Example |
|----------|-------------|---------|
| `AWS_MASTER_ACCOUNT_ID` | AWS account where S3 artifacts are stored | `123456789012` |
| `AWS_MASTER_REGION` | AWS region for the master account | `eu-west-1` |

### Setting Repository Variables

1. Go to Repository → Settings → Secrets and variables → Actions
2. Click "Variables" tab
3. Click "New repository variable"
4. Add each variable listed above

## GitHub Environments

Each deployment target (e.g., `devops11`, `dev01`, `prod01`) must be configured as a **GitHub Environment**.

### Required Environment Variables

Each environment only needs **3 variables**:

| Variable | Description | Example |
|----------|-------------|---------|
| `AWS_ACCOUNT_ID` | AWS account ID for this environment | `123456789012` |
| `AWS_REGION` | AWS region for this environment | `eu-west-1` |
| `ENVIRONMENT_TYPE` | Type of environment (see below) | `development` |

### Automatically Derived Values

The following values are **automatically derived** and do not need to be configured:

| Value | Derivation Pattern |
|-------|-------------------|
| EKS Cluster Name | `<environment>-riai-eks` (e.g., `devops11-riai-eks`) |
| Deploy Role ARN | `arn:aws:iam::<AWS_ACCOUNT_ID>:role/github-actions-deploy-eks` |
| ECR Push Role ARN | `arn:aws:iam::<AWS_ACCOUNT_ID>:role/github-actions-ecr-push` |
| ECR Read Role ARN | `arn:aws:iam::<source-account>:role/github-actions-ecr-read` |
| S3 Read Role ARN | `arn:aws:iam::<AWS_MASTER_ACCOUNT_ID>:role/github-actions-s3-read` |
| S3 Write Role ARN | `arn:aws:iam::<AWS_MASTER_ACCOUNT_ID>:role/github-actions-s3-write` |

### Standard IAM Role Names

All accounts must have these IAM roles with these exact names:

| Role Name | Purpose | Account |
|-----------|---------|---------|
| `github-actions-s3-read` | Read artifacts from S3 | Master account |
| `github-actions-s3-write` | Write artifacts to S3 | Master account |
| `github-actions-ecr-read` | Read images from ECR | Source account (build) |
| `github-actions-ecr-push` | Push images to ECR | Target account |
| `github-actions-deploy-eks` | Deploy to EKS | Each account |

### Environment Types

The `ENVIRONMENT_TYPE` variable must be one of:

| Type | Description | Typical Use |
|------|-------------|-------------|
| `sandbox` | Experimental, no SLA | devops* environments |
| `development` | Active development | dev01, dev02 |
| `test` | Integration/acceptance testing | test01, staging01, uat01 |
| `performance` | Load/performance testing | perf01 |
| `production` | Live production | prod01 |

This maps to the configuration files in `deployments/applications/<app>/environments/`:
- `sandbox.yaml`
- `development.yaml`
- `test.yaml`
- `performance.yaml`
- `production.yaml`

### Creating Environments

1. Go to Repository → Settings → Environments
2. Click "New environment"
3. Enter the environment name (e.g., `devops11`, `dev01`, `prod01`)
4. Configure protection rules if needed (required reviewers, wait timer, etc.)
5. Add the 3 required variables (click "Add variable")

### Environment Protection Rules (Recommended)

For production environments, consider adding:

- **Required reviewers**: Require approval before deployment
- **Wait timer**: Add a delay before deployment proceeds
- **Deployment branches**: Restrict which branches can deploy

## Example Configurations

### Sandbox Environment (devops11)

```yaml
# Environment: devops11
AWS_ACCOUNT_ID: "111111111111"
AWS_REGION: "eu-west-1"
ENVIRONMENT_TYPE: "sandbox"

# Derived automatically:
# - EKS Cluster: devops11-riai-eks
# - Deploy Role: arn:aws:iam::111111111111:role/github-actions-deploy-eks
# - ECR Push Role: arn:aws:iam::111111111111:role/github-actions-ecr-push
```

### Development Environment (dev01)

```yaml
# Environment: dev01
AWS_ACCOUNT_ID: "222222222222"
AWS_REGION: "eu-west-1"
ENVIRONMENT_TYPE: "development"

# Derived automatically:
# - EKS Cluster: dev01-riai-eks
# - Deploy Role: arn:aws:iam::222222222222:role/github-actions-deploy-eks
# - ECR Push Role: arn:aws:iam::222222222222:role/github-actions-ecr-push
```

### Production Environment (prod01)

```yaml
# Environment: prod01
AWS_ACCOUNT_ID: "444444444444"
AWS_REGION: "eu-west-1"
ENVIRONMENT_TYPE: "production"

# Derived automatically:
# - EKS Cluster: prod01-riai-eks
# - Deploy Role: arn:aws:iam::444444444444:role/github-actions-deploy-eks
# - ECR Push Role: arn:aws:iam::444444444444:role/github-actions-ecr-push

# Protection rules (recommended):
# - Required reviewers: 2
# - Deployment branches: main only
```

## IAM Role Requirements

### S3 Read Role (Master Account)

**Role name:** `github-actions-s3-read`

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:GetObjectVersion",
        "s3:ListBucket",
        "s3:GetBucketLocation"
      ],
      "Resource": [
        "arn:aws:s3:::312826-riai-deployment-artifacts",
        "arn:aws:s3:::312826-riai-deployment-artifacts/*"
      ]
    }
  ]
}
```

### S3 Write Role (Master Account)

**Role name:** `github-actions-s3-write`

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:GetObjectVersion",
        "s3:ListBucket",
        "s3:GetBucketLocation",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": [
        "arn:aws:s3:::312826-riai-deployment-artifacts",
        "arn:aws:s3:::312826-riai-deployment-artifacts/*"
      ]
    }
  ]
}
```

### ECR Read Role (Source Account)

**Role name:** `github-actions-ecr-read`

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["ecr:GetAuthorizationToken"],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ecr:BatchCheckLayerAvailability",
        "ecr:GetDownloadUrlForLayer",
        "ecr:BatchGetImage",
        "ecr:DescribeRepositories",
        "ecr:DescribeImages",
        "ecr:ListImages"
      ],
      "Resource": "arn:aws:ecr:*:*:repository/*"
    }
  ]
}
```

### ECR Push Role (Target Account)

**Role name:** `github-actions-ecr-push`

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["ecr:GetAuthorizationToken"],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ecr:BatchCheckLayerAvailability",
        "ecr:GetDownloadUrlForLayer",
        "ecr:BatchGetImage",
        "ecr:PutImage",
        "ecr:InitiateLayerUpload",
        "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload",
        "ecr:CreateRepository",
        "ecr:DescribeRepositories"
      ],
      "Resource": "arn:aws:ecr:*:*:repository/*"
    }
  ]
}
```

### Deploy Role (Each Account)

**Role name:** `github-actions-deploy-eks`

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "eks:DescribeCluster",
        "eks:ListClusters"
      ],
      "Resource": "*"
    }
  ]
}
```

**Note:** The deploy role also needs to be mapped in the EKS cluster's `aws-auth` ConfigMap for kubectl access.

## Trust Policy for GitHub OIDC

All roles should have a trust policy allowing GitHub Actions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:Accenture-NEU/312826_ci-cd:environment:*"
        }
      }
    }
  ]
}
```

## Workflow Usage

### Deploy Application

```bash
gh workflow run deploy-application.yml \
  -f application=my-app \
  -f version=v1.2.3 \
  -f environment=dev01
```

### Promote Artifact

```bash
gh workflow run promote-artifact.yml \
  -f application=my-app \
  -f version=v1.2.3 \
  -f target-environment=prod01
```

### Rollback

```bash
gh workflow run rollback.yml \
  -f application=my-app \
  -f environment=prod01 \
  -f reason="Critical bug in v1.2.3"
```

## Summary: What You Need to Configure

### Per Repository (once)
- `AWS_MASTER_ACCOUNT_ID` - repository variable
- `AWS_MASTER_REGION` - repository variable

### Per Environment (3 variables each)
- `AWS_ACCOUNT_ID`
- `AWS_REGION`
- `ENVIRONMENT_TYPE`

### Per AWS Account (IAM roles)
- `github-actions-deploy-eks` - for EKS deployment
- `github-actions-ecr-push` - for ECR image push
- `github-actions-ecr-read` - for ECR image read (source accounts)

### Master Account Only
- `github-actions-s3-read` - for artifact download
- `github-actions-s3-write` - for artifact upload
