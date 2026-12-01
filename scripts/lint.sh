#!/usr/bin/env bash
# Lint + typage statique dans le conteneur Podman.
set -euo pipefail
source "$(dirname "$0")/_podman.sh"

run_in_container_ci bash -c "ruff check src tests && ruff format --check src tests && mypy src"
