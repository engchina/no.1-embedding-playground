#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

# Development mode (default)
if [ "${1:-dev}" = "dev" ]; then
    echo "Starting Embedding Playground in development mode..."
    python -m playground.wsgi
elif [ "$1" = "prod" ]; then
    echo "Starting Embedding Playground with Gunicorn..."
    gunicorn \
        --config gunicorn_config/gunicorn_config.py \
        playground.wsgi:app
fi
