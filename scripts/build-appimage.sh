#!/usr/bin/env bash
# Construit l'AppImage Linux dans dist/ via le conteneur Podman.
# Prérequis : Podman (rootless). Aucun outil installé sur l'hôte.
set -euo pipefail
source "$(dirname "$0")/_podman.sh"

mkdir -p "$REPO_ROOT/dist"

run_in_container_ci bash -c '
    set -e
    python3 packaging/appimage/build_appdir.py   # PyInstaller onefile + AppDir complet
    appimagetool packaging/appimage/AppDir dist/gestion-pdf-x86_64.AppImage
    sha256sum dist/gestion-pdf-x86_64.AppImage > dist/gestion-pdf-x86_64.AppImage.sha256
    echo ">> AppImage généré : dist/gestion-pdf-x86_64.AppImage"
'
