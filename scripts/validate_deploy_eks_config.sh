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
  GOT_VALUE="$CONFIG"
  if [[ ${#GOT_VALUE} -gt 200 ]]; then
    GOT_VALUE="${GOT_VALUE:0:200}..."
  fi
  fail ".config: invalid JSON (got: ${GOT_VALUE})"
fi

CONFIG_TYPE=$(printf '%s' "$CONFIG" | jq -r 'type')
if [[ "$CONFIG_TYPE" != "object" ]]; then
  fail ".config: must be a JSON object (got: ${CONFIG_TYPE})"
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
# Rule 6: desired_count integer between 0 and MAX_DESIRED_COUNT (v1 safety cap)
# -----------------------------------------------------------------------------
MAX_DESIRED_COUNT=20
DESIRED=$(printf '%s' "$CONFIG" | jq -r '.service.desired_count // 1')
if ! [[ "$DESIRED" =~ ^[0-9]+$ ]]; then
  fail ".service.desired_count: must be integer between 0 and ${MAX_DESIRED_COUNT} (got: ${DESIRED})"
fi
if (( DESIRED > MAX_DESIRED_COUNT )); then
  fail ".service.desired_count: must be <= ${MAX_DESIRED_COUNT} in v1 (got: ${DESIRED})"
fi

# -----------------------------------------------------------------------------
# Rule 7: ingress.listener == "shared"
# -----------------------------------------------------------------------------
LISTENER=$(printf '%s' "$CONFIG" | jq -r '.ingress.listener // "shared"')
if [[ "$LISTENER" != "shared" ]]; then
  fail ".ingress.listener: must be 'shared' in v1 (got: ${LISTENER})"
fi

# -----------------------------------------------------------------------------
# Rule 8: service.health_check_path, when present, must be a non-empty path
#   - string type
#   - non-empty
#   - begins with "/"
#   - contains no CR/LF
# -----------------------------------------------------------------------------
HEALTH_CHECK_PATH_TYPE=$(printf '%s' "$CONFIG" | jq -r '.service.health_check_path | type')
if [[ "$HEALTH_CHECK_PATH_TYPE" != "null" ]]; then
  HEALTH_CHECK_PATH_RAW=$(printf '%s' "$CONFIG" | jq -c '.service.health_check_path')
  if [[ "$HEALTH_CHECK_PATH_TYPE" != "string" ]]; then
    fail ".service.health_check_path: must be string when present (got: ${HEALTH_CHECK_PATH_RAW})"
  fi

  HEALTH_CHECK_PATH=$(printf '%s' "$CONFIG" | jq -r '.service.health_check_path')
  if [[ -z "$HEALTH_CHECK_PATH" ]]; then
    fail ".service.health_check_path: must be non-empty when present (got: ${HEALTH_CHECK_PATH_RAW})"
  fi
  if [[ "$HEALTH_CHECK_PATH" != /* ]]; then
    fail ".service.health_check_path: must start with '/' (got: ${HEALTH_CHECK_PATH_RAW})"
  fi
  if [[ "$HEALTH_CHECK_PATH" == *$'\n'* || "$HEALTH_CHECK_PATH" == *$'\r'* ]]; then
    fail ".service.health_check_path: must not contain CR/LF (got: ${HEALTH_CHECK_PATH_RAW})"
  fi
fi

# -----------------------------------------------------------------------------
# Rule 8b: service.command — optional array of strings (Docker CMD override)
#   - must be array if present
#   - must be non-empty array
#   - each element must be string
#   - elements must not contain CR/LF
# -----------------------------------------------------------------------------
COMMAND_TYPE=$(printf '%s' "$CONFIG" | jq -r '.service.command | type')
if [[ "$COMMAND_TYPE" != "null" ]]; then
  if [[ "$COMMAND_TYPE" != "array" ]]; then
    fail ".service.command: must be array (got type: ${COMMAND_TYPE})"
  fi
  COMMAND_LEN=$(printf '%s' "$CONFIG" | jq -r '.service.command | length')
  if (( COMMAND_LEN == 0 )); then
    fail ".service.command: must be non-empty array when present"
  fi
  idx=0
  while IFS= read -r elem; do
    elem_type=$(printf '%s' "$CONFIG" | jq -r --argjson i "$idx" '.service.command[$i] | type')
    if [[ "$elem_type" != "string" ]]; then
      fail ".service.command[$idx]: must be string (got type: ${elem_type})"
    fi
    if [[ "$elem" == *$'\n'* || "$elem" == *$'\r'* ]]; then
      fail ".service.command[$idx]: must not contain CR/LF"
    fi
    idx=$((idx + 1))
  done < <(printf '%s' "$CONFIG" | jq -r '.service.command[]?')
fi

# -----------------------------------------------------------------------------
# Rule 9: image.* — keep Docker build inputs inside the assets/ checkout
#   - .image.dockerfile and .image.context must be RELATIVE paths
#     (no leading "/", no "..", no "~", no newlines)
#   - .image.platforms entries must match os/arch[/variant]
#   - .image.build_args keys must look like env-var names; values must not
#     contain newlines (would break the KEY=VALUE list parsed by
#     docker/build-push-action's build-args input)
# -----------------------------------------------------------------------------
IMAGE_TYPE=$(printf '%s' "$CONFIG" | jq -r '.image | type')
if [[ "$IMAGE_TYPE" != "null" && "$IMAGE_TYPE" != "object" ]]; then
  fail ".image: must be object (got type: ${IMAGE_TYPE})"
fi

validate_relative_path() {
  local field="$1" value="$2"
  if [[ -z "$value" ]]; then
    fail ".image.${field}: must be non-empty (got: empty string)"
  fi
  if [[ "$value" == /* ]]; then
    fail ".image.${field}: must be relative — no leading / (got: ${value})"
  fi
  if [[ "$value" == *..* ]]; then
    fail ".image.${field}: must not contain .. (got: ${value})"
  fi
  if [[ "$value" == *"~"* ]]; then
    fail ".image.${field}: must not contain ~ (got: ${value})"
  fi
  if [[ "$value" == *$'\n'* || "$value" == *$'\r'* ]]; then
    fail ".image.${field}: must not contain newlines (got: a value with newline char(s))"
  fi
}

# dockerfile (only validate if explicitly supplied; default "Dockerfile" is safe)
DOCKERFILE_RAW=$(printf '%s' "$CONFIG" | jq -r '.image.dockerfile // empty')
if [[ -n "$DOCKERFILE_RAW" ]]; then
  DOCKERFILE_TYPE=$(printf '%s' "$CONFIG" | jq -r '.image.dockerfile | type')
  if [[ "$DOCKERFILE_TYPE" != "string" ]]; then
    fail ".image.dockerfile: must be string (got type: ${DOCKERFILE_TYPE})"
  fi
  validate_relative_path dockerfile "$DOCKERFILE_RAW"
fi

# context (default "." is safe; only validate if explicitly supplied)
CONTEXT_RAW=$(printf '%s' "$CONFIG" | jq -r '.image.context // empty')
if [[ -n "$CONTEXT_RAW" ]]; then
  CONTEXT_TYPE=$(printf '%s' "$CONFIG" | jq -r '.image.context | type')
  if [[ "$CONTEXT_TYPE" != "string" ]]; then
    fail ".image.context: must be string (got type: ${CONTEXT_TYPE})"
  fi
  validate_relative_path context "$CONTEXT_RAW"
fi

# platforms (array of os/arch[/variant])
PLATFORMS_TYPE=$(printf '%s' "$CONFIG" | jq -r '.image.platforms | type')
if [[ "$PLATFORMS_TYPE" != "null" ]]; then
  if [[ "$PLATFORMS_TYPE" != "array" ]]; then
    fail ".image.platforms: must be array (got type: ${PLATFORMS_TYPE})"
  fi
  PLATFORM_RE='^[a-z0-9]+/[a-z0-9]+(/[a-z0-9._-]+)?$'
  while IFS= read -r p; do
    [[ -z "$p" ]] && continue
    if ! [[ "$p" =~ $PLATFORM_RE ]]; then
      fail ".image.platforms[]: must match ${PLATFORM_RE} (got: ${p})"
    fi
  done < <(printf '%s' "$CONFIG" | jq -r '.image.platforms[]?')
fi

# build_args (map of name -> string; names look like env var names; values
# must not contain newlines because the downstream consumer parses
# build-args as one KEY=VALUE per line)
BUILD_ARGS_TYPE=$(printf '%s' "$CONFIG" | jq -r '.image.build_args | type')
if [[ "$BUILD_ARGS_TYPE" != "null" ]]; then
  if [[ "$BUILD_ARGS_TYPE" != "object" ]]; then
    fail ".image.build_args: must be object (got type: ${BUILD_ARGS_TYPE})"
  fi
  ARG_KEY_RE='^[A-Za-z_][A-Za-z0-9_]*$'
  BA_KEYS=$(printf '%s' "$CONFIG" | jq -r '(.image.build_args // {}) | keys[]' 2>/dev/null || true)
  while IFS= read -r argkey; do
    [[ -z "$argkey" ]] && continue
    if ! [[ "$argkey" =~ $ARG_KEY_RE ]]; then
      fail ".image.build_args.${argkey}: key must match ${ARG_KEY_RE} (got: ${argkey})"
    fi
    argval_type=$(printf '%s' "$CONFIG" | jq -r --arg k "$argkey" '.image.build_args[$k] | type')
    if [[ "$argval_type" != "string" ]]; then
      fail ".image.build_args.${argkey}: value must be string (got type: ${argval_type})"
    fi
    argval=$(printf '%s' "$CONFIG" | jq -r --arg k "$argkey" '.image.build_args[$k]')
    if [[ "$argval" == *$'\n'* || "$argval" == *$'\r'* ]]; then
      fail ".image.build_args.${argkey}: value must not contain newlines (would break KEY=VALUE parsing in docker/build-push-action)"
    fi
  done <<< "$BA_KEYS"
fi

# -----------------------------------------------------------------------------
# Rule 9: env values
#   - must be strings
#   - if value starts with "ssm:", the suffix must be relative
#     (no leading "/", no "..", no "~", non-empty)
# -----------------------------------------------------------------------------
ENV_TYPE=$(printf '%s' "$CONFIG" | jq -r 'if .env == null then "null" else (.env | type) end')
if [[ "$ENV_TYPE" != "null" && "$ENV_TYPE" != "object" ]]; then
  fail ".env: must be object"
fi
ENV_KEYS=$(printf '%s' "$CONFIG" | jq -r '(.env // {}) | keys[]')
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
# Rule 10: forbidden top-level blocks
# -----------------------------------------------------------------------------
if [[ "$(printf '%s' "$CONFIG" | jq 'if type == "object" then has("iam") else false end')" == "true" ]]; then
  fail ".iam: per-app IAM block is not supported (D10 — single shared task role widening is a manual all-apps change)"
fi
if [[ "$(printf '%s' "$CONFIG" | jq 'if type == "object" then has("secrets") else false end')" == "true" ]]; then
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
