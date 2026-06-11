#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

python3 -m venv .venv
source "$ROOT_DIR/.venv/bin/activate"
pip install -r "$ROOT_DIR/backend/requirements.txt"

python "$ROOT_DIR/mock_services/app.py" >/tmp/devops-mock.log 2>&1 &
MOCK_PID=$!

python "$ROOT_DIR/backend/app.py" >/tmp/devops-backend.log 2>&1 &
BACKEND_PID=$!

cleanup() {
  kill "$MOCK_PID" >/dev/null 2>&1 || true
  kill "$BACKEND_PID" >/dev/null 2>&1 || true
}
trap cleanup EXIT

bash "$ROOT_DIR/scripts/start-frontend.sh"
