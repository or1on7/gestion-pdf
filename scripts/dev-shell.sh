#!/usr/bin/env bash
# Ouvre un shell interactif dans le conteneur de développement Podman.
# Nécessite uniquement Podman installé sur l'hôte (rootless).
set -euo pipefail
source "$(dirname "$0")/_podman.sh"

run_in_container bash
