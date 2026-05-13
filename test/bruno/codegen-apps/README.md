# Canvas Codegen-Apps — Bruno Collection

End-to-end tests for the canvas-codegen-apps pipeline (T2). Every request
targets the GitHub REST API; nothing is dispatched from the local machine
to AWS directly.

## Setup

1. **Install [Bruno](https://www.usebruno.com/)** (CLI: `npm i -g @usebruno/cli`).
2. **Open this folder** in Bruno: `File → Open Collection → test/bruno/codegen-apps/`.
3. **Pick the `devops18` environment** (top-right of the Bruno UI).
4. **Set the secret `github_token`** in the env panel — a PAT (or GitHub App
   token) with at minimum:
   - `actions: write` on `Accenture-NEU/312826_ci-cd` (to dispatch workflows)
   - `actions: read`  on `Accenture-NEU/312826_ci-cd` (to poll runs)
   - `contents: read` on `Accenture-NEU/312826_ci-cd` (for `actions/workflows`)

   For now the workflows emit GitHub Deployment events on the ci-cd repo, so
   no `deployments:` scope is required.

## Conventions

- **Dispatch requests (`10*` – `19*`)** create workflow runs. They return
  `204 No Content` and **do NOT** echo the run ID. Use `20-List-Recent-Runs`
  right after to find the just-started run.
- **Polling requests (`20*` – `29*`)** read run status / logs / artifacts.
- **Verification requests (`30*` – `39*`)** sanity-check the result on AWS-
  facing side (deployments list, etc.).
- **Negative tests (`90*`)** dispatch bad inputs to exercise validation paths.

## Typical happy-path flow

```
10-Deploy-Dry-Run    →    20-List-Recent-Runs  →  (wait, re-poll)
11-Deploy-Real       →    20-List-Recent-Runs  →  (wait)
12-Activate          →    20-List-Recent-Runs
13-Deactivate        →    20-List-Recent-Runs
14-Rollback          →    20-List-Recent-Runs
15-Decommission      →    20-List-Recent-Runs
```

Adjust the env vars (`application`, `user`, `assets_ref`) between runs to
target different apps.

## The `config` JSON input

The `config` body in each deploy request is a JSON **string** (escaped JSON
embedded inside the outer JSON dispatch body). The simplest valid config is:

```json
{ "service": { "container_port": 46059 } }
```

…which serialises into the dispatch body as:

```json
{ "inputs": { "config": "{ \"service\": { \"container_port\": 46059 } }" } }
```

Bruno's `body:json` block does this escaping for you when you write the
config as a Bruno variable, but you can also paste a pre-escaped string
inline.
