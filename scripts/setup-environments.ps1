<#
.SYNOPSIS
    Creates GitHub Environments with AWS variables for a given repository.

.DESCRIPTION
    Creates the environments devops11, dev01, demo01, and test01 in the
    specified GitHub repository, each configured with the correct
    AWS_ACCOUNT_ID and AWS_REGION variables as defined in CI-CD Environments.md.

    Requires the GitHub CLI (gh) to be installed and authenticated.

.PARAMETER RepoName
    The repository name within the Accenture-NEU organization
    (e.g., 312826_mkp-security-agent).

.PARAMETER Org
    GitHub organization. Defaults to Accenture-NEU.

.EXAMPLE
    .\setup-environments.ps1 -RepoName 312826_mkp-security-agent
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, HelpMessage = "Repository name (e.g., 312826_mkp-security-agent) or full Org/Repo")]
    [string]$RepoName,

    [Parameter(Mandatory = $false)]
    [string]$Org = "Accenture-NEU"
)

# If the user passed Org/Repo, split it automatically
if ($RepoName -match '/') {
    $parts = $RepoName -split '/', 2
    $Org = $parts[0]
    $RepoName = $parts[1]
}

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ─────────────────────────────────────────────────────────────────────────────
# Environment definitions (from CI-CD Environments.md)
# ─────────────────────────────────────────────────────────────────────────────
$environments = @(
    @{ Name = "devops11"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1" }
    @{ Name = "dev01";    AwsAccountId = "952787156724";  AwsRegion = "us-east-1" }
    @{ Name = "demo01";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1" }
    @{ Name = "test01";   AwsAccountId = "952787156724";  AwsRegion = "us-east-1" }
)

$repo = "$Org/$RepoName"

# ─────────────────────────────────────────────────────────────────────────────
# Pre-flight checks
# ─────────────────────────────────────────────────────────────────────────────
Write-Host "`n======================================" -ForegroundColor Cyan
Write-Host " GitHub Environment Setup" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan
Write-Host " Repository : $repo"
Write-Host " Environments: $(($environments | ForEach-Object { $_.Name }) -join ', ')"
Write-Host "======================================`n" -ForegroundColor Cyan

# Verify gh CLI is available and authenticated
try {
    $null = gh auth status 2>&1
} catch {
    Write-Error "GitHub CLI (gh) is not installed or not authenticated. Run 'gh auth login' first."
    exit 1
}

# Verify repository is accessible
try {
    $null = gh repo view $repo --json name 2>&1
} catch {
    Write-Error "Cannot access repository '$repo'. Verify the name and your permissions."
    exit 1
}

# ─────────────────────────────────────────────────────────────────────────────
# Create environments and set variables
# ─────────────────────────────────────────────────────────────────────────────
foreach ($env in $environments) {
    $envName     = $env.Name
    $accountId   = $env.AwsAccountId
    $region      = $env.AwsRegion

    Write-Host "─── $envName ───" -ForegroundColor Yellow

    # Create the environment (gh api is idempotent — creates or updates)
    Write-Host "  Creating environment..."
    gh api --method PUT "repos/$repo/environments/$envName" --silent 2>&1 | Out-Null
    Write-Host "  Environment created/verified." -ForegroundColor Green

    # Set AWS_ACCOUNT_ID variable
    Write-Host "  Setting AWS_ACCOUNT_ID = $accountId"
    gh variable set AWS_ACCOUNT_ID --repo $repo --env $envName --body $accountId

    # Set AWS_REGION variable
    Write-Host "  Setting AWS_REGION = $region"
    gh variable set AWS_REGION --repo $repo --env $envName --body $region

    Write-Host "  Done.`n" -ForegroundColor Green
}

Write-Host "======================================" -ForegroundColor Cyan
Write-Host " All environments created successfully" -ForegroundColor Cyan
Write-Host "======================================`n" -ForegroundColor Cyan
