#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="$ROOT_DIR/compose.yaml"
PURGE=0

usage() {
  cat <<'USAGE'
Usage:
  sudo ./scripts/uninstall.sh [--purge-data]

Stops and removes containers. Data volumes are preserved unless --purge-data is passed.
USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --purge-data)
      PURGE=1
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

if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  echo "Docker Compose is not installed; nothing to uninstall through this script." >&2
  exit 1
fi

cd "$ROOT_DIR"
if [ "$PURGE" -eq 1 ]; then
  docker compose -f "$COMPOSE_FILE" down -v
else
  docker compose -f "$COMPOSE_FILE" down
fi

