#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

python3 -m venv .venv
source "$ROOT_DIR/.venv/bin/activate"
pip install -r "$ROOT_DIR/backend/requirements.txt"

python "$ROOT_DIR/backend/app.py"
