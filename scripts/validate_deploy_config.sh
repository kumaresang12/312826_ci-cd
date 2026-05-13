#!/usr/bin/env bash
# =============================================================================
# Validate Deploy Config — canvas-codegen-apps
# =============================================================================
# Validates the JSON `config` dispatch input plus the top-level `application`
# and `user` slugs. Fails fast with one actionable error per rule.
#
# Error format (locked in T2 plan §12 Q8):
#   <json-path>: <message> (got: <value>)
#
# On success, emits `container_port=<n>` to $GITHUB_OUTPUT and a redacted
# summary to $GITHUB_STEP_SUMMARY (ssm: values are replaced by ***REDACTED***).
# =============================================================================

set -euo pipefail

APPLICATION=""
USER_SLUG=""
ENVIRONMENT=""
CONFIG=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --application)  APPLICATION="$2"; shift 2 ;;
    --user)         USER_SLUG="$2"; shift 2 ;;
    --environment)  ENVIRONMENT="$2"; shift 2 ;;
    --config)       CONFIG="$2"; shift 2 ;;
    *) echo "::error::unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$APPLICATION" || -z "$USER_SLUG" || -z "$ENVIRONMENT" || -z "$CONFIG" ]]; then
  echo "usage: $0 --application X --user Y --environment Z --config JSON" >&2
  exit 2
fi

fail() {
  echo "::error::$1" >&2
  exit 1
}

# Lowercase DNS-label regex, 1-32 chars. Matches a single char too.
DNS_RE='^[a-z0-9]([a-z0-9-]{0,30}[a-z0-9])?$'

# -----------------------------------------------------------------------------
# Rule 1: JSON parses
# -----------------------------------------------------------------------------
if ! printf '%s' "$CONFIG" | jq -e . >/dev/null 2>&1; then
  PARSE_ERR=$(printf '%s' "$CONFIG" | jq . 2>&1 >/dev/null | head -n 1 || true)
  fail ".config: invalid JSON (got: ${PARSE_ERR})"
fi

# -----------------------------------------------------------------------------
# Rule 2 & 3: application + user slug regex
# -----------------------------------------------------------------------------
[[ "$APPLICATION" =~ $DNS_RE ]] || \
  fail ".application: must match lowercase-DNS-label regex ${DNS_RE} (got: ${APPLICATION})"

[[ "$USER_SLUG" =~ $DNS_RE ]] || \
  fail ".user: must match lowercase-DNS-label regex ${DNS_RE} (got: ${USER_SLUG})"

# -----------------------------------------------------------------------------
# Rule 4: service.container_port (required, integer 1..65535)
# -----------------------------------------------------------------------------
CONTAINER_PORT=$(printf '%s' "$CONFIG" | jq -r '.service.container_port // empty')
if [[ -z "$CONTAINER_PORT" ]]; then
  fail ".service.container_port: required field missing (got: null)"
fi
if ! [[ "$CONTAINER_PORT" =~ ^[0-9]+$ ]]; then
  fail ".service.container_port: must be integer (got: ${CONTAINER_PORT})"
fi
if (( CONTAINER_PORT < 1 || CONTAINER_PORT > 65535 )); then
  fail ".service.container_port: must be in 1..65535 (got: ${CONTAINER_PORT})"
fi

# -----------------------------------------------------------------------------
# Rule 5: Fargate cpu/memory combo
#  https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-cpu-memory-error.html
# -----------------------------------------------------------------------------
CPU=$(printf '%s' "$CONFIG" | jq -r '.service.cpu // 1024')
MEMORY=$(printf '%s' "$CONFIG" | jq -r '.service.memory // 2048')

if ! [[ "$CPU" =~ ^[0-9]+$ ]]; then
  fail ".service.cpu: must be integer (got: ${CPU})"
fi
if ! [[ "$MEMORY" =~ ^[0-9]+$ ]]; then
  fail ".service.memory: must be integer (got: ${MEMORY})"
fi

check_fargate_combo() {
  local cpu="$1" mem="$2"
  case "$cpu" in
    256)
      [[ "$mem" =~ ^(512|1024|2048)$ ]] && return 0 ;;
    512)
      [[ "$mem" =~ ^(1024|2048|3072|4096)$ ]] && return 0 ;;
    1024)
      [[ "$mem" =~ ^(2048|3072|4096|5120|6144|7168|8192)$ ]] && return 0 ;;
    2048)
      (( mem >= 4096 && mem <= 16384 && mem % 1024 == 0 )) && return 0 ;;
    4096)
      (( mem >= 8192 && mem <= 30720 && mem % 1024 == 0 )) && return 0 ;;
    8192)
      (( mem >= 16384 && mem <= 61440 && mem % 4096 == 0 )) && return 0 ;;
    16384)
      (( mem >= 32768 && mem <= 122880 && mem % 8192 == 0 )) && return 0 ;;
  esac
  return 1
}

if ! check_fargate_combo "$CPU" "$MEMORY"; then
  fail ".service: invalid Fargate cpu/memory combo (cpu=${CPU}, memory=${MEMORY}); see https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-cpu-memory-error.html"
fi

# -----------------------------------------------------------------------------
# Rule 6: desired_count integer >= 0
# -----------------------------------------------------------------------------
DESIRED=$(printf '%s' "$CONFIG" | jq -r '.service.desired_count // 1')
if ! [[ "$DESIRED" =~ ^[0-9]+$ ]]; then
  fail ".service.desired_count: must be integer >= 0 (got: ${DESIRED})"
fi

# -----------------------------------------------------------------------------
# Rule 7: ingress.listener == "shared"
# -----------------------------------------------------------------------------
LISTENER=$(printf '%s' "$CONFIG" | jq -r '.ingress.listener // "shared"')
if [[ "$LISTENER" != "shared" ]]; then
  fail ".ingress.listener: must be 'shared' in v1 (got: ${LISTENER})"
fi

# -----------------------------------------------------------------------------
# Rule 8: env values
#   - must be strings
#   - if value starts with "ssm:", the suffix must be relative
#     (no leading "/", no "..", no "~", non-empty)
# -----------------------------------------------------------------------------
ENV_KEYS=$(printf '%s' "$CONFIG" | jq -r '(.env // {}) | keys[]' 2>/dev/null || true)
while IFS= read -r key; do
  [[ -z "$key" ]] && continue
  vtype=$(printf '%s' "$CONFIG" | jq -r --arg k "$key" '.env[$k] | type')
  if [[ "$vtype" != "string" ]]; then
    fail ".env.${key}: must be string (got type: ${vtype})"
  fi
  value=$(printf '%s' "$CONFIG" | jq -r --arg k "$key" '.env[$k]')
  if [[ "$value" == ssm:* ]]; then
    suffix="${value#ssm:}"
    if [[ -z "$suffix" ]]; then
      fail ".env.${key}: ssm: suffix is empty (got: ${value})"
    fi
    if [[ "$suffix" == /* ]]; then
      fail ".env.${key}: ssm: path must be relative — no leading / (got: ${value})"
    fi
    if [[ "$suffix" == *..* ]]; then
      fail ".env.${key}: ssm: path must not contain .. (got: ${value})"
    fi
    if [[ "$suffix" == *~* ]]; then
      fail ".env.${key}: ssm: path must not contain ~ (got: ${value})"
    fi
  fi
done <<< "$ENV_KEYS"

# -----------------------------------------------------------------------------
# Rule 9: forbidden top-level blocks
# -----------------------------------------------------------------------------
if [[ "$(printf '%s' "$CONFIG" | jq 'has("iam")')" == "true" ]]; then
  fail ".iam: per-app IAM block is not supported (D10 — single shared task role widening is a manual all-apps change)"
fi
if [[ "$(printf '%s' "$CONFIG" | jq 'has("secrets")')" == "true" ]]; then
  fail ".secrets: ECS-native secrets block is not supported in v1 (use .env with ssm: markers)"
fi

# -----------------------------------------------------------------------------
# Success
# -----------------------------------------------------------------------------
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  {
    echo "container_port=${CONTAINER_PORT}"
    echo "cpu=${CPU}"
    echo "memory=${MEMORY}"
    echo "desired_count=${DESIRED}"
  } >> "$GITHUB_OUTPUT"
fi

if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  REDACTED=$(printf '%s' "$CONFIG" | jq '
    if has("env") and (.env | type) == "object" then
      .env |= with_entries(
        if (.value | type) == "string" and (.value | startswith("ssm:")) then
          .value = "***REDACTED***"
        else . end
      )
    else . end
  ')
  {
    echo "## ✅ Deploy config validated"
    echo ""
    echo "| Field | Value |"
    echo "|---|---|"
    echo "| application | \`${APPLICATION}\` |"
    echo "| user | \`${USER_SLUG}\` |"
    echo "| environment | \`${ENVIRONMENT}\` |"
    echo "| container_port | \`${CONTAINER_PORT}\` |"
    echo "| cpu / memory | \`${CPU}\` / \`${MEMORY}\` |"
    echo "| desired_count | \`${DESIRED}\` |"
    echo ""
    echo "<details><summary>Redacted config</summary>"
    echo ""
    echo '```json'
    echo "$REDACTED"
    echo '```'
    echo ""
    echo "</details>"
  } >> "$GITHUB_STEP_SUMMARY"
fi

echo "✅ Validation passed: container_port=${CONTAINER_PORT} cpu=${CPU} memory=${MEMORY} desired_count=${DESIRED}"
