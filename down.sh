#!/usr/bin/env bash
# Tat va go container Compose (volume mac dinh giu lai).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ ! -f docker-compose.yml ]]; then
  echo "Khong tim thay docker-compose.yml trong $ROOT" >&2
  exit 1
fi

echo "==> docker compose down $@"
docker compose down "$@"

echo "Xong. De xoa luon volume model Ollama: docker compose down -v"
