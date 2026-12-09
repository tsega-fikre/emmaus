#!/usr/bin/env bash
# ==============================================================================
# EMMAUS Platform — Isolated Local Demonstration Server
#
# Runs FastAPI backend and Vite frontend against an isolated SQLite demo database.
# Strictly zero impact on live Docker containers, volumes, or live databases.
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
DEMO_DB="/tmp/emmaus_demo.db"

echo "================================================================================"
echo "  EMMAUS Platform — Isolated Demonstration Environment"
echo "================================================================================"
echo "  Backend API:  http://localhost:8001"
echo "  Dashboard UI: http://localhost:5173"
echo "  Isolated DB:  ${DEMO_DB}"
echo "================================================================================"

# 1. Seed demonstration data
echo "Ensuring isolated demo database is seeded..."
export DATABASE_URL="sqlite+aiosqlite:///${DEMO_DB}"
export BOT_SERVICE_SECRET="demo-isolated-bot-secret-key-32-chars-long!"
export PYTHONPATH="${PROJECT_ROOT}/backend"

"${PROJECT_ROOT}/backend/.venv/bin/python" /tmp/seed_demo_data.py

# 2. Check if already running
if curl -s http://localhost:8001/health >/dev/null 2>&1; then
    echo "Backend is already running on http://localhost:8001."
else
    echo "Starting backend server on port 8001..."
    "${PROJECT_ROOT}/backend/.venv/bin/uvicorn" app.main:app --host 0.0.0.0 --port 8001 &
    BACKEND_PID=$!
    echo "Backend started (PID: ${BACKEND_PID})."
fi

if curl -s http://localhost:5173/ >/dev/null 2>&1; then
    echo "Frontend is already running on http://localhost:5173."
else
    echo "Starting frontend Vite server on port 5173..."
    export NVM_DIR="$HOME/.nvm"
    [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"
    cd "${PROJECT_ROOT}/frontend"
    npx vite --host 0.0.0.0 --port 5173 &
    FRONTEND_PID=$!
    echo "Frontend started (PID: ${FRONTEND_PID})."
fi

echo ""
echo "Demo role accounts initialized in ephemeral SQLite (/tmp/emmaus_demo.db):"
echo "  Super Admin:      superadmin@church.et"
echo "  Demo Sub Admin:   demo.subadmin@church.et"
echo "  Demo Dept Head:   demo.head.spiritual@church.et"
echo "  Demo Expert:      demo.expert.spiritual@church.et"
echo "================================================================================"
