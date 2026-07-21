# Environment Status & Overview

This document provides a detailed view of all deployment environments, their current status, AWS account information, configuration, and near-future targets.

> **Last Updated:** March 2026

---

## Table of Contents

- [Status Legend](#status-legend)
- [Environment Summary](#environment-summary)
- [AWS Account Overview](#aws-account-overview)
- [Environment Details](#environment-details)
  - [Production Tier](#production-tier)
  - [Staging Tier](#staging-tier)
  - [Development Tier](#development-tier)
  - [Sandbox Tier](#sandbox-tier)
- [Near-Future Targets](#near-future-targets)

---

## Status Legend

| Status | Badge | Description |
| ------ | ----- | ----------- |
| **In Use** | 🟢 | Environment is fully operational and actively used |
| **Available** | 🟢 | Environment is fully provisioned and ready for use |
| **In Setup** | 🟡 | Environment is being provisioned or configured |
| **Planned** | 🔵 | Environment is defined and planned, provisioning not yet started |
| **Decommissioned** | 🔴 | Environment has been removed or is no longer in service |

---

## Environment Summary

| Environment | Tier | Purpose | URL | Status | Infra Type | AWS Account ID | AWS Account Name | Auto Deploy | Approval Required |
| ----------- | ---- | ------- | --- | ------ | ---------- | -------------- | ---------------- | ----------- | ----------------- |
| `prod01`    | Production  | Production workloads               | https://riai.accenture.com (may change)         | 🔵 Planned    | `production`  | `405226342779` | `PRODUCTION`  | ❌           | ✅ 2 reviewers     |
| `stage01`   | Staging     | Staging (Preproduction)            | https://riai-staging.accenture.com (may change) | 🔵 Planned    | `production`  | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `demo01`    | Staging     | Customer demos                     | https://demo01.riai-le.accenture.com            | 🟢 In Use     | `performance` | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `demo02`    | Staging     | Customer demos                     | https://demo02.riai-le.accenture.com            | 🟢 In Use     | `production`  | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `demo03`    | Staging     | Customer demos                     | https://demo03.riai-le.accenture.com            | 🟢 Available  | `production`  | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `demo04`    | Staging     | Customer demos                     | https://demo04.reinventionai.accenture.com      | 🟢 Available  | `performance` | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `sec01`     | Staging     | Scheduled security scans           | https://sec01.riai-le.accenture.com             | 🟢 Available  | `development` | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `uat01`     | Staging     | User acceptance testing            | https://uat01.riai-le.accenture.com             | 🟢 In Use     | `test`        | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `uat02`     | Staging     | User acceptance testing            | https://uat02.reinventionai.accenture.com       | 🟢 Available  | `test`        | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `perf01`    | Staging     | Performance testing                | https://perf01.riai-le.accenture.com            | 🟢 In Use     | `performance` | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `perf02`    | Staging     | Performance testing                | https://perf02.reinventionai.accenture.com      | 🟢 Available  | `performance` | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `dev01`     | Development | Active development integration     | https://dev01.riai-le.accenture.com             | 🟢 In Use     | `development` | `952787156724` | `DEV&TEST`    | ✅           | ✅ 1 reviewer      |
| `dev02`     | Development | Active development integration     | https://dev02.reinventionai.accenture.com       | 🟢 Available  | `development` | `952787156724` | `DEV&TEST`    | ✅           | ✅ 1 reviewer      |
| `test01`    | Development | Automated integration testing      | https://test01.riai-le.accenture.com            | 🟢 Available  | `test`        | `952787156724` | `DEV&TEST`    | ✅ (on PR)   | ✅ 1 reviewer      |
| `test02`    | Development | Automated integration testing      | https://test02.reinventionai.accenture.com      | 🟢 Available  | `test`        | `952787156724` | `DEV&TEST`    | ✅ (on PR)   | ✅ 1 reviewer      |
| `devops11`  | Sandbox     | PE-devops Team                     | https://devops11.riai-le.accenture.com          | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `devops14`  | Sandbox     | IaC Test Sandbox 1   fp            | https://devops14.riai-le.accenture.com          | 🟡 In Setup   | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `devops15`  | Sandbox     | automated deployment - new region  | https://devops15.riai-le.accenture.com          | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `devops16`  | Sandbox     | IaC Test Sandbox 3 - ?             | https://devops16.riai-le.accenture.com          | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `devops17`  | Sandbox     | Marketplace Sandbox                | https://devops17.riai-le.accenture.com          | 🟢 Available  | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `devops18`  | Sandbox     | Automation Sandbox                 | https://devops18.riai-le.accenture.com          | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `devops19`  | Sandbox     | IaC Test Sandbox 3 - SecGov        | https://devops19.riai-le.accenture.com          | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `devops20`  | Sandbox     | IaC Test Sandbox - IaC Team        | https://devops20.riai-le.accenture.com          | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `umpsbx01`  | Sandbox     | Sandbox environment for UMP        | https://umpsbx01.riai-le.accenture.com          | 🟢 Available  | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `umpdev01`  | Development | QA and test environment for UMP    | https://umpdev01.riai-le.accenture.com          | 🟢 Available  | `development` | `952787156724` | `DEV&TEST`    | ✅           | ✅ 1 reviewer      |
| `umpdemo`   | Staging     | Demo environment for UMP           | https://umpdemo.riai-le.accenture.com           | 🟢 Available  | `development` | `219024422597` | `STAGING`     | ✅           | ✅ 1 reviewer      |
| `train`     | Staging     | Training Environment               | https://train.riai-le.accenture.com             | 🟢 In Use     | `production`  | `219024422597` | `STAGING`     | ❌           | ✅ 1 reviewer      |
| `sbeng01`   | Sandbox     | Canvas                             | https://sbeng01.riai-le.accenture.com           | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `sbeng10`   | Sandbox     | Integration Hub                    | https://sbeng10.riai-le.accenture.com           | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `sbeng20`   | Sandbox     | Enterprise Memory                  | https://sbeng20.riai-le.accenture.com           | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `sbeng30`   | Sandbox     | Tools & Control Tower              | https://sbeng30.riai-le.accenture.com           | 🟢 In Use     | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `sbeng41`   | Sandbox     | Marketplace Super Admin            | https://sbeng41.riai-le.accenture.com           | 🟢 Available  | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `sbeng42`   | Sandbox     | Marketplace - test adobe bg        | https://sbeng42.riai-le.accenture.com           | 🟢 Available  | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `adobe`     | Production  | Adobe  BG                          | https://adobe-bg.reinventionai.accenture.com    | 🟢 Available  | `production`  | `557629718895` | `ADOBE`       | ❌           | ✅ 1 reviewer      |
| `oracle`    | Production  | Oracle BG                          | https://oracle-bg.reinventionai.accenture.com   | 🟢 Available  | `production`  | `965859022872` | `ORACLE`      | ❌           | ✅ 1 reviewer      |
| `sap`       | Production  | SAP BG                             | https://sap-bg.reinventionai.accenture.com      | 🟢 Available  | `production`  | `089266763605` | `SAP`         | ❌           | ✅ 1 reviewer      |
| `pega`      | Production  | Pega BG                            | https://pega-bg.reinventionai.accenture.com     | 🟢 Available  | `production`  | `719152986677` | `PEGA`        | ❌           | ✅ 1 reviewer      |
| `myisp`     | Production  | MyISP                              | https://myisp.reinventionai.accenture.com       | 🟢 Available  | `production`  | `659916668623` | `MYISP`       | ❌           | ✅ 1 reviewer      |
| `taksbx01`  | Sandbox     | Takeda                             | https://taksbx01.reinventionai.accenture.com    | 🟢 Available  | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `rtrsbx01`  | Sandbox     |                                    | https://rtrsbx01.reinventionai.accenture.com    | 🟢 Available  | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `tltsbx01`  | Sandbox     | Talent Acquisition                 | https://tltsbx01.reinventionai.accenture.com    | 🟢 Available  | `sandbox`     | `787673060237` | `SANDBOX`     | ❌           | ❌                 |
| `banking`   | Production  | Banking BG                         | https://banking-bg.reinventionai.accenture.com  | 🟢 Available  | `production`  | `197180824431` | `BANKING`     | ❌           | ✅ 1 reviewer      |

> The **Infra Type** column indicates the infrastructure configuration profile used when provisioning services (e.g., Kafka) for that environment. For full type definitions and per-service settings, see [CI-CD Strategy — Infrastructure Configuration Types](./CI-CD%20Strategy.md#infrastructure-configuration-types). 

---

## AWS Account Overview

The environments are distributed across four dedicated AWS accounts to provide strong isolation between tiers:

| AWS Account ID | Account Name         | Tier        | Environments                       | Region      |
| -------------- | -------------------- | ----------- | ---------------------------------- | ----------- |
| `405226342779` | `312826-prod`        | Production  | `prod01`                           | `us-east-1` |
| `219024422597` | `312826-staging`     | Staging     | `demo01`, `uat01`, `perf01`, `demo02`, `demo03`, `demo04`, `uat02`, `perf02`, `sec01`        | `us-east-1` |
| `952787156724` | `312826-engineering` | Development | `dev01`, `dev02`, `test01`, `test02`                  | `us-east-1` |
| `787673060237` | `312826-sandbox`     | Sandbox     | `devops11`, `devops15`, `devops16`, `devops17`, `devops18`, `devops19` | `us-east-1` |
| `557629718895` | `RIAI_PG1`           | adobe?       | `adobe` | `us-east-1` |
| `341796273831` | `RIAI_PG3`           | adgp?       | `adgp` | `us-east-1` |
| `965859022872` | `RIAI_PG4`           | oracle?       | `oracle` | `us-east-1` |
| `089266763605` | `RIAI_PG6`           | sap?       | `sap` | `us-east-1` |
| `719152986677` | `RIAI_PG2`           | pega?       | `pega` | `us-east-1` |
| `659916668623` | `RIAI_PG5`           | myisp?       | `myisp` | `us-east-1` |

---

## Environment Details (not yet reviewed!)
todo: Inform about the Platform modules that are installed there (or simply add all - which is currently our default)

### Production Tier

---

#### `prod01` — Production

| Property | Value |
| -------- | ----- |
| **Status** | 🔵 Planned |
| **Purpose** | Hosts production workloads serving end users |
| **AWS Account ID** | `405226342779` |
| **AWS Account Name** | `312826-prod` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `production` |
| **Branch Sources** | `main`, `hotfix/*` |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ✅ — 2 reviewers (`@platform-team`, `@tech-leads`) |
| **Wait Timer** | 5 minutes (recommended) |
| **Prevent Self-Review** | ✅ |

**Allowed image tags for deployment:** `sha-<commit>`, `v<semver>`, `latest`

**Notes:**
- Only images built from `main` or `hotfix/*` branches may be deployed here.
- All deployments require explicit approval from two designated reviewers before execution.
- Rollback is performed by redeploying a previous `sha-<commit>` or `v<semver>` tag via the deploy pipeline in `312826_Infrastructure`.

---

### Staging Tier

All staging environments share the `312826-staging` AWS account (`219024422597`). They are used for pre-production validation, demos, and performance benchmarking before changes are promoted to production.

---

#### `uat01` — User Acceptance Testing

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 In Use |
| **Purpose** | Stakeholder and end-user validation of upcoming releases |
| **AWS Account ID** | `219024422597` |
| **AWS Account Name** | `312826-staging` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `test` |
| **Branch Sources** | `main`, `release/*`, `hotfix/*` |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ✅ — 1 reviewer |

**Notes:**
- Kubernetes namespace and OIDC role provisioning are in progress.
- GitHub Environment has been created; branch protection rules and reviewer assignment are pending.
- Hotfix branches (`hotfix/*`) may be deployed here for urgent pre-production validation.

---

#### `demo01` — Demo

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 In Use |
| **Purpose** | Stable, curated environment for customer and stakeholder demos |
| **AWS Account ID** | `219024422597` |
| **AWS Account Name** | `312826-staging` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `production` |
| **Branch Sources** | `dev`, `release/*` |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ✅ — 1 reviewer |

**Notes:**
- Data seeding and fixture management strategy for demo data is to be defined.
- Autoscaling is limited and should be reviewed before using this environment for higher-load demos.

---

#### `demo02` — Demo

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 In Use |
| **Purpose** | Stable, curated environment for customer and stakeholder demos |
| **AWS Account ID** | `219024422597` |
| **AWS Account Name** | `312826-staging` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `production` |
| **Branch Sources** | `dev`, `release/*` |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ✅ — 1 reviewer |

**Notes:**
- Data seeding and fixture management strategy for demo data is to be defined.

---

#### `perf01` — Performance Testing

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 Available |
| **Purpose** | Load testing, stress testing, and performance benchmarking |
| **AWS Account ID** | `219024422597` |
| **AWS Account Name** | `312826-staging` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `performance` |
| **Branch Sources** | `dev`, `release/*` |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ✅ — 1 reviewer |

**Notes:**
- Requires dedicated node groups with controlled resource limits to produce reproducible benchmark results.
- Load testing tooling (e.g., k6, Locust) and baseline metrics are yet to be defined.
- Environment should be isolated from `uat01` and `demo01` to avoid resource contention within the shared staging account.

---

### Development Tier

Both development environments share the `312826-engineering` AWS account (`952787156724`) and support automated deployments triggered by branch activity.

---

#### `dev01` — Development

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 In Use |
| **Purpose** | Continuous integration target for the `dev` branch; used by engineers for day-to-day testing |
| **AWS Account ID** | `952787156724` |
| **AWS Account Name** | `312826-engineering` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `development` |
| **Branch Sources** | `dev` |
| **Auto Deploy** | ✅ — triggered on every merge to `dev` |
| **Manual Deploy** | ✅ |
| **Approval Required** | ❌ |

**Deployed image tags:** `sha-<commit>`, `branch-dev`, `dev-latest`

**Notes:**
- GitHub Environment is configured with branch restriction to `dev`.
- Automatic deployment is orchestrated by the `deploy.yml` workflow in `312826_Infrastructure`.
- A daily scheduled redeploy of `dev-latest` is planned to ensure environment freshness.

---

#### `test01` — Integration Testing

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 In Use |
| **Purpose** | Automated integration tests executed against every open pull request targeting `dev` or `main` |
| **AWS Account ID** | `952787156724` |
| **AWS Account Name** | `312826-engineering` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `test` |
| **Branch Sources** | `feat/*`, `bugfix/*` |
| **Auto Deploy** | ✅ — triggered automatically when a PR is opened or updated |
| **Manual Deploy** | ✅ |
| **Approval Required** | ❌ |

**Deployed image tags:** `sha-<commit>`, `pr-<number>`

**Notes:**
- Each PR gets its own ephemeral deployment slot identified by the `pr-<number>` image tag.
- Environments are cleaned up automatically when the pull request is closed or merged.
- Integration test results are reported back to the PR as GitHub status checks.

---

### Sandbox Tier

Sandbox environments all reside in the `312826-sandbox` AWS account (`787673060237`). They are available to individual engineers for experimentation, spike work, and infrastructure validation. There are no branch restrictions or approvals — any branch can be deployed manually.

---

#### `devops11` — Sandbox 1

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 In Use |
| **Purpose** | Personal sandbox environment for experimentation and infrastructure spikes |
| **AWS Account ID** | `787673060237` |
| **AWS Account Name** | `312826-sandbox` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `sandbox` |
| **Branch Sources** | Any |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ❌ |

---

#### `devops15` — Sandbox 2

| Property | Value |
| -------- | ----- |
| **Status** | 🟡 In Setup |
| **Purpose** | Personal sandbox environment for experimentation and infrastructure spikes |
| **AWS Account ID** | `787673060237` |
| **AWS Account Name** | `312826-sandbox` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `sandbox` |
| **Branch Sources** | Any |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ❌ |

**Notes:**
- EKS cluster provisioning is in progress.
- GitHub Environment entry and OIDC role will be created upon cluster readiness.

---

#### `devops16` — Sandbox 3

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 In Use |
| **Purpose** | Personal sandbox environment for experimentation and infrastructure spikes |
| **AWS Account ID** | `787673060237` |
| **AWS Account Name** | `312826-sandbox` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `sandbox` |
| **Branch Sources** | Any |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ❌ |

---

#### `devops17` — Marketplace Sandbox

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 Available |
| **Purpose** | Marketplace sandbox environment for marketplace-related experimentation and infrastructure spikes |
| **AWS Account ID** | `787673060237` |
| **AWS Account Name** | `312826-sandbox` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `sandbox` |
| **Branch Sources** | Any |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ❌ |

---

#### `devops18` — Automation Sandbox

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 In Use |
| **Purpose** | Automation sandbox environment for experimentation and infrastructure spikes |
| **AWS Account ID** | `787673060237` |
| **AWS Account Name** | `312826-sandbox` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `sandbox` |
| **Branch Sources** | Any |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ❌ |

---

#### `devops19` — IaC Test Sandbox

| Property | Value |
| -------- | ----- |
| **Status** | 🟢 In Use |
| **Purpose** | IaC test sandbox environment for experimentation and infrastructure spikes |
| **AWS Account ID** | `787673060237` |
| **AWS Account Name** | `312826-sandbox` |
| **AWS Region** | `us-east-1` |
| **Platform** | AWS EKS |
| **Infra Type** | `sandbox` |
| **Branch Sources** | Any |
| **Auto Deploy** | ❌ |
| **Manual Deploy** | ✅ |
| **Approval Required** | ❌ |
---

## Near-Future Targets

The table below outlines the planned steps to bring all environments to **In Use** status, ordered by priority.

| Priority | Target Status | Action Required | Owner | Target Date |
| -------- | ------------- | --------------- | ----- | ----------- |
| 4 | `perf01` | Provision dedicated EKS node group; select and configure load testing tooling; define baseline metrics | Platform Team | Q3 2026 |
| 6 | `prod01` | Complete production EKS cluster hardening; finalize reviewer assignments; run full DR test | Platform + Security Team | Q3 2026 |

### Milestone: Full Environment Chain Operational

The goal is to have the complete environment promotion chain — `test01` → `dev01` → `uat01` → `demo01` / `perf01` → `prod01` — fully operational by **end of Q3 2026**, enabling end-to-end automated and gated deployments as described in the [CI-CD Strategy](./CI-CD%20Strategy.md).

---

> For GitHub Environment configuration steps (variables, branch protections, OIDC roles), refer to the **GitHub Environment Setup** section in [CI-CD Strategy.md](./CI-CD%20Strategy.md#github-environment-setup).
