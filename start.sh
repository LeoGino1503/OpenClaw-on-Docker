#!/usr/bin/env bash
# Khoi dong backend + Ollama bang Docker Compose (tu thu muc chua script).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ ! -f docker-compose.yml ]]; then
  echo "Khong tim thay docker-compose.yml trong $ROOT" >&2
  exit 1
fi

if [[ ! -f .env ]]; then
  echo "Canh bao: chua co file .env. Chay: cp .env.example .env && chinh noi dung." >&2
fi

echo "==> docker compose up -d --build"
docker compose up -d --build

echo ""
echo "==> Trang thai:"
docker compose ps

echo ""
echo "API:     http://localhost:8000"
echo "Swagger: http://localhost:8000/docs"
echo ""
echo "Neu dung Ollama lan dau, pull model (vi du mistral):"
echo "  docker exec -it ollama ollama pull mistral"
