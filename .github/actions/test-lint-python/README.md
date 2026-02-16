# Test & Lint Reusable Action

This action runs linting, type checking, and tests with coverage for Python projects. It is designed to be used in GitHub Actions workflows for consistent quality checks.

## Inputs
- `python-version`: Python version to use (default: `3.11`)
- `requirements-file`: Path to requirements.txt (default: `requirements.txt`)
- `lint-paths`: Space-separated paths to lint (default: `app service middleware data tests`)
- `coverage-threshold`: Coverage fail-under threshold (%) (default: `80`)

## Example Usage

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout Repository
        uses: actions/checkout@v4
      - name: Test & Lint (Reusable Action)
        uses: Accenture-NEU/312826_Infrastructure/.github/actions/test-lint-python@dev
        with:
          python-version: '3.11'
          requirements-file: requirements.txt
          lint-paths: 'app service middleware data tests'
          coverage-threshold: '80'
```

## Outputs
- Uploads `coverage.xml` as an artifact named `coverage-report` (retained for 7 days).

## Maintainers
- RIAI-SRE Team
