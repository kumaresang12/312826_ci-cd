#!/usr/bin/env bash
# =============================================================================
# Render ECS Task Definition — canvas-codegen-apps
# =============================================================================
# Consumes the validated dispatch inputs + the `config` JSON + the resolved
# image URI, and emits a JSON file suitable for
#   aws ecs register-task-definition --cli-input-json file://<path>
#
# `ssm:`-marked env values are resolved at this point via aws ssm get-parameter
# (--with-decryption). The resolved literals are baked into the task-def's
# environment[] block. Resolved values are NEVER logged — only their keys.
#
# Expects these env vars to be set (by setup-ecs-access in the same job):
#   ECS_TASK_EXECUTION_ROLE_ARN
#   ECS_TASK_ROLE_ARN
#   ECS_LOG_GROUP_NAME
# =============================================================================

set -euo pipefail

APPLICATION=""
USER_SLUG=""
ENVIRONMENT=""
CONFIG=""
IMAGE_URI=""
IMAGE_DIGEST=""
AWS_REGION_INPUT=""
AWS_ACCOUNT_ID=""
OUTPUT_PATH=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --application)     APPLICATION="$2"; shift 2 ;;
    --user)            USER_SLUG="$2"; shift 2 ;;
    --environment)     ENVIRONMENT="$2"; shift 2 ;;
    --config)          CONFIG="$2"; shift 2 ;;
    --image-uri)       IMAGE_URI="$2"; shift 2 ;;
    --image-digest)    IMAGE_DIGEST="$2"; shift 2 ;;
    --aws-region)      AWS_REGION_INPUT="$2"; shift 2 ;;
    --aws-account-id)  AWS_ACCOUNT_ID="$2"; shift 2 ;;
    --output-path)     OUTPUT_PATH="$2"; shift 2 ;;
    *) echo "::error::unknown arg: $1" >&2; exit 2 ;;
  esac
done

for v in APPLICATION USER_SLUG ENVIRONMENT CONFIG IMAGE_URI IMAGE_DIGEST AWS_REGION_INPUT AWS_ACCOUNT_ID; do
  if [[ -z "${!v}" ]]; then
    echo "::error::missing required arg: $v" >&2
    exit 2
  fi
done

EXPECTED_ECR_PREFIX="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION_INPUT}.amazonaws.com/"
if [[ "$IMAGE_URI" != "${EXPECTED_ECR_PREFIX}"* ]]; then
  echo "::error::IMAGE_URI must point to the expected ECR registry (${EXPECTED_ECR_PREFIX}); got: ${IMAGE_URI}" >&2
  exit 2
fi

: "${ECS_TASK_EXECUTION_ROLE_ARN:?ECS_TASK_EXECUTION_ROLE_ARN must be set (run setup-ecs-access first)}"
: "${ECS_TASK_ROLE_ARN:?ECS_TASK_ROLE_ARN must be set (run setup-ecs-access first)}"
: "${ECS_LOG_GROUP_NAME:?ECS_LOG_GROUP_NAME must be set (run setup-ecs-access first)}"

# Naming / paths
FAMILY="${ENVIRONMENT}-canvas-codegen-apps-${USER_SLUG}-${APPLICATION}"
FAMILY="${FAMILY:0:255}"
CONTAINER_NAME="$APPLICATION"
STREAM_PREFIX="${USER_SLUG}/${APPLICATION}"

# Extract from config (validation already done by validate_deploy_config.sh)
CONTAINER_PORT=$(printf '%s' "$CONFIG" | jq -r '.service.container_port')
CPU=$(printf '%s' "$CONFIG" | jq -r '.service.cpu // 1024')
MEMORY=$(printf '%s' "$CONFIG" | jq -r '.service.memory // 2048')
COMMAND_JSON=$(printf '%s' "$CONFIG" | jq -c '.service.command // empty')

# -----------------------------------------------------------------------------
# Resolve env values; ssm: markers go through SSM
# -----------------------------------------------------------------------------
SSM_BASE="/${ENVIRONMENT}/riai/canvas/codegen-apps/userapps/${USER_SLUG}/${APPLICATION}"

resolve_ssm() {
  local suffix="$1" path="${SSM_BASE}/$1"
  local val
  if ! val=$(aws ssm get-parameter \
        --name "$path" \
        --with-decryption \
        --region "$AWS_REGION_INPUT" \
        --query 'Parameter.Value' \
        --output text 2>/dev/null); then
    echo "::error::Failed to resolve SSM parameter: ${path}" >&2
    return 1
  fi
  printf '%s' "$val"
}

ENV_JSON='[]'
RESOLVED_COUNT=0
ENV_KEYS=$(printf '%s' "$CONFIG" | jq -r '(.env // {}) | keys[]' 2>/dev/null || true)
while IFS= read -r key; do
  [[ -z "$key" ]] && continue
  raw=$(printf '%s' "$CONFIG" | jq -r --arg k "$key" '.env[$k]')
  if [[ "$raw" == ssm:* ]]; then
    suffix="${raw#ssm:}"
    value=$(resolve_ssm "$suffix") || exit 1
    RESOLVED_COUNT=$((RESOLVED_COUNT + 1))
    echo "  + env.${key} <- ssm:${suffix} (value redacted)"
  else
    value="$raw"
  fi
  ENV_JSON=$(printf '%s' "$ENV_JSON" | jq --arg k "$key" --arg v "$value" '. + [{"name":$k,"value":$v}]')
done <<< "$ENV_KEYS"

if (( RESOLVED_COUNT > 0 )); then
  echo "🔐 Resolved ${RESOLVED_COUNT} ssm: marker(s) from ${SSM_BASE}/"
fi

# -----------------------------------------------------------------------------
# Build container def + task def
# -----------------------------------------------------------------------------
# No container-level healthCheck is emitted. ECS treats the task's RUNNING
# state as service-stability for `aws ecs wait services-stable`, and the
# ALB target group's HTTP health check (configured by ecs-deploy-service
# on .service.health_check_path) is the authoritative readiness gate
# before traffic is routed. Hard-coding `curl` here would break distroless,
# scratch, and minimal-Alpine base images that do not ship curl. If a
# future codegen-app needs a container-level probe, add an opt-in
# .service.container_health_check block to the config schema and render
# it conditionally here.

# Build base container definition
CONTAINER_DEF=$(jq -n \
  --arg name "$CONTAINER_NAME" \
  --arg image "$IMAGE_URI" \
  --argjson port "$CONTAINER_PORT" \
  --argjson env "$ENV_JSON" \
  --arg log_group "$ECS_LOG_GROUP_NAME" \
  --arg log_region "$AWS_REGION_INPUT" \
  --arg log_prefix "$STREAM_PREFIX" \
  '{
    name: $name,
    image: $image,
    essential: true,
    portMappings: [
      { containerPort: $port, protocol: "tcp" }
    ],
    environment: $env,
    logConfiguration: {
      logDriver: "awslogs",
      options: {
        "awslogs-group": $log_group,
        "awslogs-region": $log_region,
        "awslogs-stream-prefix": $log_prefix
      }
    }
  }')

# Add command override if specified
if [[ -n "$COMMAND_JSON" ]]; then
  CONTAINER_DEF=$(printf '%s' "$CONTAINER_DEF" | jq --argjson cmd "$COMMAND_JSON" '. + {command: $cmd}')
  echo "📋 Using custom command: $COMMAND_JSON"
fi

TASK_DEF=$(jq -n \
  --arg family "$FAMILY" \
  --arg exec_role "$ECS_TASK_EXECUTION_ROLE_ARN" \
  --arg task_role "$ECS_TASK_ROLE_ARN" \
  --arg cpu "$CPU" \
  --arg memory "$MEMORY" \
  --argjson container "$CONTAINER_DEF" \
  --arg user "$USER_SLUG" \
  --arg app "$APPLICATION" \
  --arg env "$ENVIRONMENT" \
  '{
    family: $family,
    taskRoleArn: $task_role,
    executionRoleArn: $exec_role,
    networkMode: "awsvpc",
    requiresCompatibilities: ["FARGATE"],
    cpu: $cpu,
    memory: $memory,
    containerDefinitions: [$container],
    tags: [
      { key: "user",        value: $user },
      { key: "application", value: $app  },
      { key: "environment", value: $env  },
      { key: "Managed-By",  value: "canvas-codegen" }
    ]
  }')

OUT="${OUTPUT_PATH:-${RUNNER_TEMP:-/tmp}/task-def.json}"
printf '%s\n' "$TASK_DEF" > "$OUT"

if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  {
    echo "family=${FAMILY}"
    echo "task-def-path=${OUT}"
  } >> "$GITHUB_OUTPUT"
fi

if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  {
    echo "## 📝 Task definition rendered"
    echo ""
    echo "| Item | Value |"
    echo "|---|---|"
    echo "| Family         | \`${FAMILY}\` |"
    echo "| Image URI      | \`${IMAGE_URI}\` |"
    echo "| Image digest   | \`${IMAGE_DIGEST}\` |"
    echo "| CPU / memory   | \`${CPU}\` / \`${MEMORY}\` |"
    echo "| Container port | \`${CONTAINER_PORT}\` |"
    echo "| SSM markers resolved | \`${RESOLVED_COUNT}\` |"
  } >> "$GITHUB_STEP_SUMMARY"
fi

echo "✅ Task definition rendered: ${OUT}"
echo "   family=${FAMILY}"
echo "   image=${IMAGE_URI}"
echo "   digest=${IMAGE_DIGEST}"
echo "   cpu=${CPU} memory=${MEMORY} port=${CONTAINER_PORT}"
