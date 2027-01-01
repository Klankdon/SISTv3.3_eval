#!/usr/bin/env bash
set -euo pipefail

echo "=== SIST v3.3 Evaluation Sandbox Launcher ==="

if ! command -v docker >/dev/null 2>&1; then
    echo "[ERROR] Docker is not installed or not in PATH."
    exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
    echo "[ERROR] Docker Compose v2 is required ('docker compose')."
    exit 1
fi

if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp ".env.example" ".env"
        echo "[INFO] Created .env from .env.example."
        echo "[ACTION] Edit .env with secure passwords, then re-run ./start.sh"
        exit 1
    else
        echo "[ERROR] Missing .env and .env.example."
        exit 1
    fi
fi

COMPOSE_ARGS=()
if [ "${1:-}" = "--tools" ]; then
    COMPOSE_ARGS+=(--profile tools)
    echo "[INFO] Starting stack with pgAdmin enabled..."
else
    echo "[INFO] Starting core stack (use './start.sh --tools' to include pgAdmin)..."
fi

docker compose "${COMPOSE_ARGS[@]}" up --build -d

echo ""
echo "[OK] SIST v3.3 Sandbox is starting up:"
echo "  - Gateway API (/bake, /health): http://localhost:8000/health"
echo "  - Thinktank UI (/extract):      http://localhost:8001/"
if [ "${1:-}" = "--tools" ]; then
    echo "  - pgAdmin:                      http://localhost:8080/"
fi
