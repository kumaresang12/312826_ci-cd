<#
.SYNOPSIS
  Reviews ECR image-scan vulnerability findings for the image tags listed in an
  external file (default: scripts/ecr-images.txt).

.DESCRIPTION
  This account uses Amazon Inspector ENHANCED continuous scanning, whose scan
  status is "ACTIVE" (basic scanning uses "COMPLETE"); both are handled.
  Findings are read via `aws ecr describe-image-scan-findings`.

  Image list format (pipe-separated, one per line):
      <deployment-name> | <ecr-repository> | <image-tag>
  Blank lines and #-comments are ignored; whitespace around | is trimmed.
  Use UNKNOWN as the repository when no ECR repo is known yet.

.PARAMETER ImagesFile
  Path to the image list. Defaults to scripts/ecr-images.txt next to this script.

.PARAMETER Region
  AWS region. Defaults to us-east-1.

.PARAMETER FailOn
  CRITICAL or HIGH -> exit 1 if any finding at/above that level is found.

.EXAMPLE
  ./scripts/ecr-vuln-scan.ps1
.EXAMPLE
  ./scripts/ecr-vuln-scan.ps1 -ImagesFile .\my-list.txt -Region us-east-1
.EXAMPLE
  ./scripts/ecr-vuln-scan.ps1 -FailOn CRITICAL
#>
[CmdletBinding()]
param(
  [string]$ImagesFile,
  [string]$Region = "us-east-1",
  [ValidateSet("", "CRITICAL", "HIGH")]
  [string]$FailOn = ""
)

# Native tools (aws) legitimately write to stderr (e.g. ImageNotFoundException for
# a tag that isn't in ECR). Do NOT let that stderr become a terminating error.
$ErrorActionPreference = "Continue"
try { $PSNativeCommandUseErrorActionPreference = $false } catch { }

if (-not $ImagesFile) {
  $ImagesFile = Join-Path $PSScriptRoot "ecr-images.txt"
}
if (-not (Test-Path $ImagesFile)) {
  Write-Host "ERROR: Image list not found: $ImagesFile" -ForegroundColor Red
  exit 2
}

Write-Host "Image list: $ImagesFile"
Write-Host "Region:     $Region"
Write-Host ""

# Parse the list -> array of [deployment, repo, tag]
$entries = @()
foreach ($raw in Get-Content -LiteralPath $ImagesFile) {
  $line = $raw.Trim()
  if ($line -eq "" -or $line.StartsWith("#")) { continue }
  $parts = $line.Split("|")
  if ($parts.Count -lt 3) { continue }
  $entries += ,@($parts[0].Trim(), $parts[1].Trim(), $parts[2].Trim())
}

$total = $entries.Count
Write-Host "Scanning $total images against ECR ($Region)..." -ForegroundColor Cyan
Write-Host ""

# Totals / counters
$tCrit = 0; $tHigh = 0; $tMed = 0; $tLow = 0
$nOK = 0; $nNoConfig = 0; $nNotFound = 0; $nExpired = 0; $nOther = 0

$fmt = "{0,-34} {1,-46} {2,-9} {3,5} {4,5} {5,5} {6,5}  {7}"
Write-Host ($fmt -f "DEPLOYMENT","REPO:TAG","STATUS","CRIT","HIGH","MED","LOW","NOTE")
Write-Host ("-" * 123)

$idx = 0
foreach ($e in $entries) {
  $dep, $repo, $tag = $e
  $idx++
  Write-Host ("[{0,2}/{1,2}] checking {2,-34} {3} ..." -f $idx, $total, $dep, "$repo`:$tag") -ForegroundColor DarkGray

  if ($repo -eq "UNKNOWN") {
    Write-Host ($fmt -f $dep,"(no ECR repo known)","-","-","-","-","-","MISSING CONFIG") -ForegroundColor Yellow
    $nNoConfig++
    continue
  }

  # One call: status + the four severity counts, tab-separated text.
  $query = "[imageScanStatus.status," +
           "imageScanFindings.findingSeverityCounts.CRITICAL," +
           "imageScanFindings.findingSeverityCounts.HIGH," +
           "imageScanFindings.findingSeverityCounts.MEDIUM," +
           "imageScanFindings.findingSeverityCounts.LOW]"

  $out = aws ecr describe-image-scan-findings `
            --region $Region `
            --repository-name $repo `
            --image-id "imageTag=$tag" `
            --query $query `
            --output text 2>$null

  # $out may be $null (image/scan not found) or a tab-separated line.
  $status = ""; $c = 0; $h = 0; $m = 0; $l = 0
  if ($out) {
    $f = ($out -split "`t")
    $status = $f[0]
    $c = if ($f[1] -and $f[1] -ne "None") { [int]$f[1] } else { 0 }
    $h = if ($f[2] -and $f[2] -ne "None") { [int]$f[2] } else { 0 }
    $m = if ($f[3] -and $f[3] -ne "None") { [int]$f[3] } else { 0 }
    $l = if ($f[4] -and $f[4] -ne "None") { [int]$f[4] } else { 0 }
  }

  switch ($status) {
    { $_ -eq "ACTIVE" -or $_ -eq "COMPLETE" } {
      $tCrit += $c; $tHigh += $h; $tMed += $m; $tLow += $l; $nOK++
      $color = if ($c -gt 0) { "Red" } elseif ($h -gt 0) { "Magenta" } else { "Green" }
      Write-Host ($fmt -f $dep,"$repo`:$tag","OK",$c,$h,$m,$l,"") -ForegroundColor $color
    }
    "SCAN_ELIGIBILITY_EXPIRED" {
      $nExpired++
      Write-Host ($fmt -f $dep,"$repo`:$tag","EXPIRED","?","?","?","?","image >90d idle - needs rescan/re-push") -ForegroundColor Yellow
    }
    { $_ -eq "" -or $_ -eq "None" } {
      $nNotFound++
      Write-Host ($fmt -f $dep,"$repo`:$tag","NOTFOUND","-","-","-","-","tag not present in ECR") -ForegroundColor Yellow
    }
    default {
      $nOther++
      Write-Host ($fmt -f $dep,"$repo`:$tag",$status,"?","?","?","?","unexpected scan status") -ForegroundColor Yellow
    }
  }
}

Write-Host ""
Write-Host ("TOTALS (scanned images)  CRITICAL={0}  HIGH={1}  MEDIUM={2}  LOW={3}" -f $tCrit,$tHigh,$tMed,$tLow) -ForegroundColor Cyan
Write-Host ("Images: OK={0}  NotFound={1}  Expired={2}  MissingConfig={3}  Other={4}" -f $nOK,$nNotFound,$nExpired,$nNoConfig,$nOther)

if ($FailOn -eq "CRITICAL" -and $tCrit -gt 0) { exit 1 }
if ($FailOn -eq "HIGH" -and ($tCrit -gt 0 -or $tHigh -gt 0)) { exit 1 }
exit 0
