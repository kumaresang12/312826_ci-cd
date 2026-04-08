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
| `demo01` | 1 | - | `dev`, `release/*` |
| `dev01` | - | - | `dev` |
| `test01` | - | - | All |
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

### 6. Label Strategy for Kubernetes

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

### 7. OIDC Configuration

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
