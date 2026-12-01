#!/usr/bin/env bash
# Lance la suite de tests (pytest, GUI headless via xvfb) dans le conteneur Podman.
# Usage : scripts/test.sh [options pytest ex: -k scan]
set -euo pipefail
source "$(dirname "$0")/_podman.sh"

# Pas de xvfb-run : il bloque indéfiniment si Xvfb ne démarre pas en conteneur
# rootless. Les tests GUI utilisent QT_QPA_PLATFORM=offscreen (défini dans l'image).
run_in_container_ci bash -c "QT_QPA_PLATFORM=offscreen python3 -m pytest $*"
