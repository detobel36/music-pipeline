#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

docker compose up --build --detach core-api
trap 'docker compose stop core-api >/dev/null 2>&1 || true' EXIT

OPENAPI_URL="http://127.0.0.1:8000/openapi.json"
RETRY_COUNT=0
MAX_RETRIES=30

until curl --fail --silent --show-error "$OPENAPI_URL" -o "$ROOT_DIR/packages/openapi-client/openapi.json"; do
  if [ "$RETRY_COUNT" -ge "$MAX_RETRIES" ]; then
    echo "Failed to fetch OpenAPI schema after $MAX_RETRIES retries." >&2
    exit 1
  fi
  RETRY_COUNT=$((RETRY_COUNT + 1))
  sleep 1
done

echo "OpenAPI schema written to packages/openapi-client/openapi.json"
