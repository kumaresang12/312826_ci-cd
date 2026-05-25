# Checkov Security Scan Action

A reusable GitHub Action for running Checkov security and compliance scans on Infrastructure as Code (IaC) files.

## Features

- 🔒 Security and compliance scanning for multiple IaC frameworks
- 📊 Multiple output formats (CLI, JSON, SARIF, JUnit XML)
- ⚙️ Highly configurable with sensible defaults
- 📤 Automatic artifact upload of scan results
- 🔗 SARIF integration with GitHub Security tab
- 🎯 Support for baseline comparisons and check exclusions

## Mandatory Inputs

| Input | Description | Example |
|-------|-------------|---------|
| `directory` | Directory to scan for IaC files | `aws/foundation` |
| `framework` | IaC framework to scan | `terraform`, `cloudformation`, `kubernetes`, `helm`, `arm` |

## Optional Inputs

| Input | Description | Default | Example |
|-------|-------------|---------|---------|
| `soft-fail` | Don't fail pipeline on findings | `false` | `true` |
| `output-format` | Output format | `cli` | `sarif`, `json`, `junitxml` |
| `output-file-path` | Path to save results | `checkov-results` | `reports/checkov` |
| `skip-check` | Comma-separated check IDs to skip | `''` | `CKV_AWS_1,CKV_AWS_2` |
| `compact` | Show only failed checks | `false` | `true` |
| `quiet` | Quiet mode | `false` | `true` |
| `download-external-modules` | Download external Terraform modules | `true` | `false` |
| `checkov-version` | Checkov version to use | `latest` | `2.3.123` |
| `baseline` | Path to baseline file | `''` | `.checkov.baseline` |

## Outputs

| Output | Description |
|--------|-------------|
| `exit-code` | Exit code from Checkov scan (0 = pass, 1 = findings) |

## Usage Examples

### Basic Usage (Terraform)

```yaml
- name: Checkout code
  uses: actions/checkout@v6

- name: Run Checkov Scan
  uses: ./.github/actions/checkov-scan
  with:
    directory: 'aws/foundation'
    framework: 'terraform'
```

### Advanced Usage with SARIF Upload

```yaml
- name: Run Checkov with SARIF
  uses: ./.github/actions/checkov-scan
  with:
    directory: 'aws/aurora'
    framework: 'terraform'
    output-format: 'sarif'
    skip-check: 'CKV_AWS_144,CKV_AWS_145'
    download-external-modules: 'true'
```

### Soft-Fail Mode for Reporting Only

```yaml
- name: Run Checkov (Report Only)
  uses: ./.github/actions/checkov-scan
  with:
    directory: 'aws'
    framework: 'terraform'
    soft-fail: 'true'
    output-format: 'json'
    compact: 'true'
```

### Multiple Framework Scanning

```yaml
jobs:
  scan-terraform:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: ./.github/actions/checkov-scan
        with:
          directory: 'terraform'
          framework: 'terraform'
  
  scan-kubernetes:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: ./.github/actions/checkov-scan
        with:
          directory: 'k8s'
          framework: 'kubernetes'
```

### Using Baseline for Incremental Scanning

```yaml
- name: Run Checkov with Baseline
  uses: ./.github/actions/checkov-scan
  with:
    directory: 'aws/foundation'
    framework: 'terraform'
    baseline: '.checkov.baseline'
```

## Supported Frameworks

- `terraform` - Terraform/OpenTofu
- `cloudformation` - AWS CloudFormation
- `kubernetes` - Kubernetes manifests
- `helm` - Helm charts
- `arm` - Azure Resource Manager templates
- `bicep` - Azure Bicep
- `dockerfile` - Dockerfiles
- `github_actions` - GitHub Actions workflows
- And many more...

## SARIF Integration

When using `output-format: 'sarif'`, results are automatically uploaded to GitHub Security tab. Ensure your workflow has:

```yaml
permissions:
  contents: read
  security-events: write
```

## Common Check IDs to Skip

You may want to skip certain checks based on your organization's policies:

- `CKV_AWS_144` - Ensure that S3 bucket has cross-region replication enabled
- `CKV_AWS_145` - Ensure that S3 buckets are encrypted with KMS
- `CKV_TF_1` - Ensure Terraform module sources use a commit hash

## Artifacts

Scan results are automatically uploaded as artifacts with:
- **Name**: `checkov-results-{framework}`
- **Retention**: 30 days
- **Contents**: All output files matching the specified format

## Requirements

This action runs on Linux runners and requires:
- Python 3.11
- Internet access to install Checkov from PyPI

## Troubleshooting

### External Module Download Failures

If scanning fails due to external module downloads:
```yaml
with:
  download-external-modules: 'false'
```

### Too Many Findings

Use soft-fail mode while establishing baseline:
```yaml
with:
  soft-fail: 'true'
  compact: 'true'
```

### Specific Check Failures

Skip problematic checks temporarily:
```yaml
with:
  skip-check: 'CKV_AWS_1,CKV_AWS_2'
```

## References

- [Checkov Documentation](https://www.checkov.io/)
- [Checkov Check List](https://www.checkov.io/5.Policy%20Index/all.html)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)
