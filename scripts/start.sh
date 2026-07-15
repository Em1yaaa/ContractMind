#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

if [[ ! -f .env ]]; then
  echo "Missing .env. Run: cp .env.example .env"
  exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

docker compose --env-file .env config --quiet
docker compose --env-file .env up -d
docker compose --env-file .env ps

echo "ContractMind infrastructure is starting."
echo "RabbitMQ: http://localhost:${RABBITMQ_MANAGEMENT_PORT:-15672}"
echo "MinIO:    http://localhost:${MINIO_CONSOLE_PORT:-9001}"
