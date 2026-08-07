# ECR Vulnerability Scanning Scripts

Two complementary PowerShell scripts for checking container image vulnerabilities — one queries AWS ECR directly, the other parses an ISD/ISSUES CSV export.

---

## Requirements

| Requirement | Details |
|---|---|
| PowerShell | 5.1+ or PowerShell 7+ |
| AWS CLI | Configured with credentials for the target account |
| AWS permissions | `ecr:DescribeImageScanFindings`, `ecr:DescribeImages`, `ecr:DescribeRepositories` |
| Image list file | `ecr-images.txt` (or any pipe-separated file in the same format) |
| CSV export | ISD/ISSUES export (for `csv-vuln-report.ps1` only) |

---

## Image List Format

Both scripts accept an image list file via `-ImagesFile`. Format is pipe-separated, one image per line:

```
<deployment-name> | <ecr-repository> | <image-tag>
```

- Blank lines and lines starting with `#` are ignored
- Use `UNKNOWN` as the repository when the ECR repo is not yet known — the row is reported as `MISSING CONFIG` and skipped
- Whitespace around `|` is trimmed

**Example:**
```
canvas-backend   | reinvention-ai/canvas-backend  | SP16v1.0.4
security-api     | sre-devops/security-api         | sha-d2f9f65
construct-ui     | UNKNOWN                         | V1.0.4
```

**Available image list files:**

| File | Contents |
|---|---|
| `ecr-images.txt` | Full UAT01 deployment inventory |
| `ecr-images-canvas.txt` | Canvas + related images subset |
| `ecr-images-sre-cp.txt` | `sre-devops/security-api` + `cp-superadmin` images |

---

## `ecr-vuln-scan.ps1`

Queries AWS ECR directly for scan findings on each image in the list.

### How it works

1. Reads the image list file
2. For each image, calls `aws ecr describe-image-scan-findings` to retrieve the scan status and severity counts
3. Prints a table with `CRITICAL / HIGH / MEDIUM / LOW` counts per image
4. Prints grand totals and a status breakdown at the end
5. Exits with code `1` if `-FailOn` threshold is breached (for CI/CD use)

### Scan statuses

| Status | Meaning |
|---|---|
| `OK` | Scan found (ACTIVE or COMPLETE) — counts are accurate |
| `EXPIRED` | Image >90 days idle — scan eligibility expired, needs re-push |
| `NOTFOUND` | Tag does not exist in ECR |
| `MISSING CONFIG` | Repository set to `UNKNOWN` in the image list |

### Parameters

| Parameter | Required | Default | Description |
|---|---|---|---|
| `-ImagesFile` | No | `scripts/ecr-images.txt` | Path to the image list file |
| `-Region` | No | `us-east-1` | AWS region |
| `-FailOn` | No | _(none)_ | Exit 1 if findings exist at this level: `CRITICAL` or `HIGH` |

### Examples

```powershell
# Scan all images in the default list
.\scripts\ecr-vuln-scan.ps1

# Scan a specific subset
.\scripts\ecr-vuln-scan.ps1 -ImagesFile .\scripts\ecr-images-canvas.txt

# Fail the build if any CRITICAL findings are found
.\scripts\ecr-vuln-scan.ps1 -ImagesFile .\scripts\ecr-images-canvas.txt -FailOn CRITICAL
```

---

## `csv-vuln-report.ps1`

Parses an ISD/ISSUES CSV export and cross-references findings against a specific set of images.

### How it works

1. Imports the CSV and filters to `Asset Type = Container Image` rows with the specified statuses (default: `Active` + `Reopened`)
2. **With `-ImagesFile`:** matches each `repo:tag` exactly against the `Asset Primary Identifier` column — only the deployed tag is checked, not all tags in the export. Deduplicates findings by CVE + Package to avoid cluster-multiplied counts
3. **Without `-ImagesFile`:** filters by `-Filter` substring, `-Status`, and `-Repo`, then groups by full image ref for a per-tag summary
4. Computes `Overdue = YES` where `Age > Threshold` (both columns from the CSV)
5. Prints a summary table and totals including overdue count
6. Optionally exports to CSV or Markdown depending on the `-ExportPath` extension

### Parameters

| Parameter | Required | Default | Description |
|---|---|---|---|
| `-CsvPath` | **Yes** | — | Path to the ISD/ISSUES CSV export |
| `-ImagesFile` | No | _(none)_ | Path to the image list file — enables exact tag matching mode |
| `-Filter` | No | `reinvention-ai` | Substring filter on the image ref (non-ImagesFile mode only). Pass `""` for all images |
| `-Status` | No | `Active, Reopened` | Issue statuses to include. Pass `@()` for all statuses |
| `-Repo` | No | _(none)_ | One or more repo name segments to narrow results (non-ImagesFile mode only) |
| `-Detail` | No | _(off)_ | List every individual CVE finding instead of the per-image summary |
| `-ExportPath` | No | _(none)_ | Output file path. `.csv` exports as CSV, `.md` exports as a Markdown table |
| `-FailOn` | No | _(none)_ | Exit 1 if findings exist at this level: `CRITICAL` or `HIGH` |

### Examples

```powershell
# Per-image summary for our deployed images
.\scripts\csv-vuln-report.ps1 `
  -CsvPath "$HOME\Downloads\ISD_ISSUES_export_2026-08-03_916.csv" `
  -ImagesFile .\scripts\ecr-images-canvas.txt

# Full CVE detail exported to Markdown
.\scripts\csv-vuln-report.ps1 `
  -CsvPath "$HOME\Downloads\ISD_ISSUES_export_2026-08-03_916.csv" `
  -ImagesFile .\scripts\ecr-images-canvas.txt `
  -Detail `
  -ExportPath .\scripts\vuln-detail.md

# Narrow to a specific repo, detail in terminal
.\scripts\csv-vuln-report.ps1 `
  -CsvPath "$HOME\Downloads\ISD_ISSUES_export_2026-08-03_916.csv" `
  -Repo canvas-em-web `
  -Detail

# Fail CI if any HIGH or CRITICAL findings exist
.\scripts\csv-vuln-report.ps1 `
  -CsvPath "$HOME\Downloads\ISD_ISSUES_export_2026-08-03_916.csv" `
  -ImagesFile .\scripts\ecr-images.txt `
  -FailOn HIGH
```

### Output columns (summary mode with `-ImagesFile`)

| Column | Description |
|---|---|
| `Deployment` | Deployment name from the image list |
| `Image` | `repo:tag` being checked |
| `CRIT / HIGH / MED / LOW` | Unique finding counts (deduplicated by CVE + Package) |
| `TOTAL` | Total unique findings |
| `Note` | `no findings in export` or `MISSING CONFIG` |

### Output columns (detail mode)

| Column | Description |
|---|---|
| `Deployment` | Deployment name |
| `Image` | `repo:tag` |
| `Severity` | Critical / High / Medium / Low |
| `CVE` | CVE identifier |
| `Package` | Affected package |
| `FixedIn` | Version where the fix is available (if any) |
| `Status` | Issue status (Active / Reopened) |
| `Age` | Days since first reported |
| `Threshold` | SLA threshold in days |
| `Overdue` | `YES` if Age > Threshold, otherwise `No` |
