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
      - 'feat/**'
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
          - test01
          - dev01
          - demo01
          - perf01
          - uat01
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
          
          # feat/bugfix branch push
          elif [[ "$REF_NAME" == feat/* ]] || [[ "$REF_NAME" == bugfix/* ]]; then
            ENVIRONMENT="test01"
            SHOULD_DEPLOY="false"  # Deploy on PR, not push
          
          # Hotfix branch push
          elif [[ "$REF_NAME" == hotfix/* ]]; then
            ENVIRONMENT="test01"
            SHOULD_DEPLOY="true"
          
          # Release branch push
          elif [[ "$REF_NAME" == release/* ]]; then
            ENVIRONMENT="demo01"
            SHOULD_DEPLOY="true"
          
          # Pull request
          elif [ "$EVENT" == "pull_request" ]; then
            ENVIRONMENT="test01"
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
            if [[ "$REF_NAME" == feat/* ]] || [[ "$REF_NAME" == release/* ]]; then
              # feat/release = minor bump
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