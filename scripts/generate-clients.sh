#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

INPUT_JSON="$ROOT_DIR/packages/openapi-client/openapi.json"
OUTPUT_TS="$ROOT_DIR/packages/openapi-client/src/core-api.ts"

if [ ! -f "$INPUT_JSON" ]; then
  echo "OpenAPI schema not found: $INPUT_JSON" >&2
  exit 1
fi

mkdir -p "$(dirname "$OUTPUT_TS")"
npm exec --yes openapi-typescript "$INPUT_JSON" > "$OUTPUT_TS"

echo "Generated OpenAPI client at $OUTPUT_TS"
