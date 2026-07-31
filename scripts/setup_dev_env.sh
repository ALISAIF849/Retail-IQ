#!/usr/bin/env bash
# Bootstraps a local development environment for RetailIQ on macOS/Linux.
# Usage: ./scripts/setup_dev_env.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Creating virtual environment (.venv)..."
python3 -m venv "$REPO_ROOT/.venv"

echo "Installing dependencies..."
"$REPO_ROOT/.venv/bin/pip" install --upgrade pip
"$REPO_ROOT/.venv/bin/pip" install -r "$REPO_ROOT/requirements.txt"

if [ ! -f "$REPO_ROOT/.env" ]; then
    cp "$REPO_ROOT/.env.example" "$REPO_ROOT/.env"
    echo "Created .env from .env.example — edit it with real local values."
else
    echo ".env already exists — leaving it untouched."
fi

echo "Done. Activate the environment with: source .venv/bin/activate"
