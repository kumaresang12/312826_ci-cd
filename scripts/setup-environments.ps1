<#
.SYNOPSIS
    Creates GitHub Environments with AWS variables for one or more repositories.

.DESCRIPTION
    Creates the environments used by applications in the specified GitHub repositories, each configured with the correct
    AWS_ACCOUNT_ID, AWS_REGION, and ENVIRONMENT_TYPE variables for this subset of environments from
    CI-CD Environments.md.

    When invoked without parameters, processes all repositories in the built-in list.
    You can also pass one or more repository names to process a subset.

    Requires the GitHub CLI (gh) to be installed and authenticated.

.PARAMETER RepoNames
    One or more repository names within the organization (e.g., 312826_mkp-security-agent).
    If omitted, all repositories in the default list are processed.

.PARAMETER Org
    GitHub organization. Defaults to Accenture-NEU.

.EXAMPLE
    .\setup-environments.ps1
    # Processes all repositories in the default list.

.EXAMPLE
    .\setup-environments.ps1 -RepoNames 312826_mkp-ui, 312826_mkp-api
    # Processes only the specified repositories.

.EXAMPLE
    .\setup-environments.ps1 312826_mkp-security-agent
    # Processes a single repository.
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $false, Position = 0,
        HelpMessage = "Repository name(s). If omitted, all default repositories are processed.")]
    [string[]]$RepoNames,

    [Parameter(Mandatory = $false)]
    [string]$Org = "Accenture-NEU"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# -----------------------------------------------------------------------------
# Default repository list
# -----------------------------------------------------------------------------
$defaultRepos = @(
    "312826_ci-cd"
    "312826_mkp-ui"
    "312826_mkp-api"
    "312826_mkp-db"
    "312826_mkp-scmmcp"
    "312826_mkp-mcp"
    "312826_mkp-databasemcp"
    "312826_mkp-vectormcp"
    "312826_mkp-secretstoremcp"
    "312826_mkp-objectstoremcp"
    "312826_mkp-a2avalidator"
    "312826_mkp-security-agent"
    "312826_mkp-compliance-generation"
    "312826_mkp-code-structure"
    "312826_mkp-responsible-ai"
    "312826_Tools"
    "312826_Canvas"
    "312826_Canvas-Agents"
    "312826_Control-Tower"
    "312826_Enterprise-Memory"
    "312826_Integration-Hub"
    "312826_Connectors"
    "312826_notifications-lib"
    "312826_Construct_VSCode"
    "312826_assets"
    "312826_sre-sec-and-gov-control-plane-api"
    "312826_OPA"
    "312826_sre-sec-and-gov-control-plane-audit-consumer"
    "312826_sre-sec-and-gov-control-plane-otel-consumer"
    "312826_architecture_blueprints"
)

if (-not $RepoNames) {
    $RepoNames = $defaultRepos
}

# Normalise: if the user passed Org/Repo, split it automatically
$RepoNames = $RepoNames | ForEach-Object {
    if ($_ -match '/') { ($_ -split '/', 2)[1] } else { $_ }
}

# -----------------------------------------------------------------------------
# Environment definitions (from CI-CD Environments.md)
# -----------------------------------------------------------------------------
$environments = @(
    @{ Name = "demo01";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "performance" }
    @{ Name = "demo02";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
    @{ Name = "demo03";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
    @{ Name = "demo04";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "performance" }
    @{ Name = "train";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
    @{ Name = "uat01";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "test" }
    @{ Name = "uat02";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "test" }
    @{ Name = "perf01";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "performance" }
    @{ Name = "perf02";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "performance" }
    @{ Name = "sec01";   AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "development" }
    @{ Name = "dev01";    AwsAccountId = "952787156724";  AwsRegion = "us-east-1"; EnvironmentType = "development" }
    @{ Name = "dev02";    AwsAccountId = "952787156724";  AwsRegion = "us-east-1"; EnvironmentType = "development" }
    @{ Name = "test01";   AwsAccountId = "952787156724";  AwsRegion = "us-east-1"; EnvironmentType = "test" }
    @{ Name = "test02";   AwsAccountId = "952787156724";  AwsRegion = "us-east-1"; EnvironmentType = "test" }
    @{ Name = "umpdev01";   AwsAccountId = "952787156724";  AwsRegion = "us-east-1"; EnvironmentType = "development" }
    @{ Name = "devops11"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "devops15"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "devops16"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "devops17"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "devops18"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "devops19"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "umpsbx01"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "sbeng01"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "sbeng10"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "sbeng20"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "sbeng30"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "sbeng41"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "sbeng42"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "sbeng50"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "taksbx01"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "tltsbx01"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "rtrsbx01"; AwsAccountId = "787673060237";  AwsRegion = "us-east-1"; EnvironmentType = "sandbox" }
    @{ Name = "adobe"; AwsAccountId = "557629718895";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
    @{ Name = "umpdemo"; AwsAccountId = "219024422597";  AwsRegion = "us-east-1"; EnvironmentType = "development" }
    @{ Name = "oracle"; AwsAccountId = "965859022872";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
    @{ Name = "sap"; AwsAccountId = "089266763605";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
    @{ Name = "pega"; AwsAccountId = "719152986677";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
    @{ Name = "myisp"; AwsAccountId = "659916668623";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
    @{ Name = "adgp"; AwsAccountId = "341796273831";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
    @{ Name = "banking"; AwsAccountId = "197180824431";  AwsRegion = "us-east-1"; EnvironmentType = "production" }
)

# -----------------------------------------------------------------------------
# Pre-flight checks
# -----------------------------------------------------------------------------

# Verify gh CLI is available and authenticated
try {
    $null = gh auth status 2>&1
} catch {
    Write-Error "GitHub CLI (gh) is not installed or not authenticated. Run 'gh auth login' first."
    exit 1
}

Write-Host "`n======================================" -ForegroundColor Cyan
Write-Host " GitHub Environment Setup" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan
Write-Host " Organization : $Org"
Write-Host " Repositories : $($RepoNames.Count)"
Write-Host " Environments : $(($environments | ForEach-Object { $_.Name }) -join ', ')"
Write-Host "======================================`n" -ForegroundColor Cyan

$failedRepos = @()

foreach ($RepoName in $RepoNames) {
    $repo = "$Org/$RepoName"

    Write-Host "`n+======================================" -ForegroundColor Magenta
    Write-Host "| Repository: $repo" -ForegroundColor Magenta
    Write-Host "+======================================`n" -ForegroundColor Magenta

    # Verify repository is accessible
    try {
        $null = gh repo view $repo --json name 2>&1
    } catch {
        Write-Warning "Cannot access repository '$repo'. Skipping."
        $failedRepos += $repo
        continue
    }

    # -- Create environments and set variables --
    foreach ($env in $environments) {
        $envName     = $env.Name
        $accountId   = $env.AwsAccountId
        $region      = $env.AwsRegion

        Write-Host "  --- $envName ---" -ForegroundColor Yellow

        # Create the environment (gh api is idempotent - creates or updates)
        Write-Host "    Creating environment..."
        gh api --method PUT "repos/$repo/environments/$envName" --silent 2>&1 | Out-Null
        Write-Host "    Environment created/verified." -ForegroundColor Green

        # Set AWS_ACCOUNT_ID variable
        Write-Host "    Setting AWS_ACCOUNT_ID = $accountId"
        gh variable set AWS_ACCOUNT_ID --repo $repo --env $envName --body $accountId

        # Set AWS_REGION variable
        Write-Host "    Setting AWS_REGION = $region"
        gh variable set AWS_REGION --repo $repo --env $envName --body $region

        # Set ENVIRONMENT_TYPE variable
        Write-Host "    Setting ENVIRONMENT_TYPE = $($env.EnvironmentType)"
        gh variable set ENVIRONMENT_TYPE --repo $repo --env $envName --body $env.EnvironmentType

        Write-Host "    Done.`n" -ForegroundColor Green
    }

    Write-Host "  All environments created for $RepoName." -ForegroundColor Green
}

Write-Host "`n======================================" -ForegroundColor Cyan
Write-Host " Setup complete" -ForegroundColor Cyan
if ($failedRepos.Count -gt 0) {
    $skippedList = $failedRepos -join ', '
    Write-Host " Skipped ($($failedRepos.Count)): $skippedList" -ForegroundColor Yellow
}
$successCount = $RepoNames.Count - $failedRepos.Count
Write-Host " Processed: $successCount / $($RepoNames.Count) repositories" -ForegroundColor Cyan
Write-Host "======================================`n" -ForegroundColor Cyan
