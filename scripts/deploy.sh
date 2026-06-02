#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT_DIR/.env"
ENV_EXAMPLE="$ROOT_DIR/.env.example"
COMPOSE_FILE="$ROOT_DIR/compose.yaml"

PUBLISH_INTERFACE=""
API_PORT=""
CLI_PORT=""
REBUILD=0
ACTION="deploy"

usage() {
  cat <<'USAGE'
Usage:
  sudo ./scripts/deploy.sh [--interface ADDRESS] [--api-port PORT] [--cli-port PORT] [--rebuild]
  sudo ./scripts/deploy.sh --status
  sudo ./scripts/deploy.sh --logs

Options:
  --interface ADDRESS  Host interface for published ports, for example 0.0.0.0 or 127.0.0.1
  --api-port PORT      HTTP API port
  --cli-port PORT      Telnet CLI port
  --rebuild            Rebuild application containers before starting
  --status             Show container status
  --logs               Follow service logs
USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --interface)
      PUBLISH_INTERFACE="${2:?missing interface}"
      shift 2
      ;;
    --api-port)
      API_PORT="${2:?missing API port}"
      shift 2
      ;;
    --cli-port)
      CLI_PORT="${2:?missing CLI port}"
      shift 2
      ;;
    --rebuild)
      REBUILD=1
      shift
      ;;
    --status)
      ACTION="status"
      shift
      ;;
    --logs)
      ACTION="logs"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 2
      ;;
  esac
done

log() {
  printf '[dx-spot-collector] %s\n' "$*"
}

require_root_for_deploy() {
  if [ "$ACTION" = "deploy" ] && [ "$(id -u)" -ne 0 ]; then
    echo "Deployment installs host packages and must be run with sudo/root." >&2
    exit 1
  fi
}

load_os() {
  if [ ! -r /etc/os-release ]; then
    echo "Cannot detect OS: /etc/os-release is missing." >&2
    exit 1
  fi
  # shellcheck disable=SC1091
  source /etc/os-release
  OS_ID="${ID:-}"
  OS_VERSION="${VERSION_ID:-}"
}

validate_os() {
  load_os
  case "$OS_ID:$OS_VERSION" in
    ubuntu:24.04|almalinux:10*|almalinux:10.*)
      ;;
    *)
      echo "Unsupported OS: ${PRETTY_NAME:-$OS_ID $OS_VERSION}" >&2
      echo "Supported targets are Ubuntu Server 24.04 and AlmaLinux 10." >&2
      exit 1
      ;;
  esac
}

install_dependencies() {
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    return
  fi

  log "Installing container runtime and Compose support"
  if [ "$OS_ID" = "ubuntu" ]; then
    apt-get update
    apt-get install -y ca-certificates curl docker.io docker-compose-v2
    systemctl enable --now docker
  elif [ "$OS_ID" = "almalinux" ]; then
    dnf install -y dnf-plugins-core curl
    if ! command -v docker >/dev/null 2>&1; then
      dnf config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
      dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    fi
    systemctl enable --now docker
  fi
}

compose() {
  docker compose -f "$COMPOSE_FILE" "$@"
}

ensure_env() {
  if [ ! -f "$ENV_FILE" ]; then
    cp "$ENV_EXAMPLE" "$ENV_FILE"
    chmod 600 "$ENV_FILE"
    generated_password="$(python3 - <<'PY'
import secrets
import string

alphabet = string.ascii_letters + string.digits
print("".join(secrets.choice(alphabet) for _ in range(32)))
PY
)"
    update_env POSTGRES_PASSWORD "$generated_password" "no-backup"
    log "Created .env with generated database password"
  fi

  backup_env_if_needed
  [ -n "$PUBLISH_INTERFACE" ] && update_env PUBLISH_INTERFACE "$PUBLISH_INTERFACE" "no-backup"
  [ -n "$API_PORT" ] && update_env API_PORT "$API_PORT" "no-backup"
  [ -n "$CLI_PORT" ] && update_env CLI_PORT "$CLI_PORT" "no-backup"
}

backup_env_if_needed() {
  if [ -n "$PUBLISH_INTERFACE$API_PORT$CLI_PORT" ] && [ -f "$ENV_FILE" ]; then
    cp "$ENV_FILE" "$ENV_FILE.bak.$(date +%Y%m%d%H%M%S)"
  fi
}

update_env() {
  key="$1"
  value="$2"
  if grep -q "^${key}=" "$ENV_FILE"; then
    sed -i "s|^${key}=.*|${key}=${value}|" "$ENV_FILE"
  else
    printf '%s=%s\n' "$key" "$value" >>"$ENV_FILE"
  fi
}

env_value() {
  key="$1"
  default="$2"
  if [ -f "$ENV_FILE" ] && grep -q "^${key}=" "$ENV_FILE"; then
    grep "^${key}=" "$ENV_FILE" | tail -n 1 | cut -d= -f2-
  else
    printf '%s' "$default"
  fi
}

wait_for_http() {
  name="$1"
  url="$2"
  for _ in $(seq 1 60); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      log "$name is healthy"
      return 0
    fi
    sleep 2
  done
  echo "$name did not become healthy: $url" >&2
  compose ps
  exit 1
}

run_deploy() {
  require_root_for_deploy
  validate_os
  install_dependencies
  ensure_env

  cd "$ROOT_DIR"
  if [ "$REBUILD" -eq 1 ]; then
    log "Building containers"
    compose build --pull
  fi

  log "Starting stack"
  compose up -d --build

  api_port="$(env_value API_PORT 8080)"
  collector_health_port="$(env_value COLLECTOR_HEALTH_PORT 8081)"
  wait_for_http "API" "http://127.0.0.1:${api_port}/health"
  wait_for_http "Collector health endpoint" "http://127.0.0.1:${collector_health_port}/health"

  publish_interface="$(env_value PUBLISH_INTERFACE 0.0.0.0)"
  cli_port="$(env_value CLI_PORT 5959)"
  log "Deployment complete"
  cat <<EOF

HTTP API:
  http://${publish_interface}:${api_port}/health
  http://${publish_interface}:${api_port}/docs

Telnet CLI:
  telnet ${publish_interface} ${cli_port}

Useful commands:
  sudo ./scripts/deploy.sh --status
  sudo ./scripts/deploy.sh --logs
EOF
}

case "$ACTION" in
  deploy)
    run_deploy
    ;;
  status)
    compose ps
    ;;
  logs)
    compose logs -f --tail=200
    ;;
esac
