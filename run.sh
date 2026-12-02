#!/usr/bin/env bash
set -euo pipefail

# Absolute path of the directory containing this script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Run from the project root so uv finds pyproject.toml / .venv
cd "$SCRIPT_DIR"

exec uv run "$SCRIPT_DIR/src/main.py" "$@"