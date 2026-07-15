#!/usr/bin/env bash
set -uo pipefail

failures=0

check_command() {
  local name="$1"
  local command_name="$2"
  shift 2

  if command -v "$command_name" >/dev/null 2>&1; then
    printf '[OK] %-10s ' "$name"
    "$@" 2>&1 | head -n 1
  else
    printf '[MISSING] %s (%s)\n' "$name" "$command_name"
    failures=$((failures + 1))
  fi
}

echo "Checking ContractMind development tools..."
check_command "Java" java java -version
check_command "Maven" mvn mvn -version
check_command "Node.js" node node --version

if command -v python3 >/dev/null 2>&1; then
  check_command "Python" python3 python3 --version
else
  check_command "Python" python python --version
fi

check_command "Docker" docker docker --version

if command -v docker >/dev/null 2>&1; then
  if docker compose version >/dev/null 2>&1; then
    printf '[OK] %-10s ' "Compose"
    docker compose version
  else
    echo "[MISSING] Docker Compose v2 (docker compose)"
    failures=$((failures + 1))
  fi
fi

if (( failures > 0 )); then
  echo "Environment check failed: ${failures} required tool(s) missing."
  exit 1
fi

echo "Environment check passed."

