#!/usr/bin/env bash
# Construit le ZIP portable Windows (gestion-pdf-windows-x64.zip).
#
# IMPORTANT : PyInstaller ne se cross-compile pas fiablement depuis Linux.
# Ce script doit être exécuté SUR WINDOWS (runner windows-latest de la CI
# GitHub Actions, qui fournit bash, ou un poste Windows avec Git Bash) avec
# Python 3.12+ installé :
#     python -m pip install -e ".[dev]"
#     scripts/build-windows-zip.sh
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p dist/windows

echo ">> PyInstaller (dossier dist/windows/gestion-pdf)"
python -m PyInstaller --clean --noconfirm \
    --distpath dist/windows --workpath dist/windows-build \
    packaging/windows/gestion-pdf.spec

bundle="dist/windows/gestion-pdf"
if [ ! -f "$bundle/gestion-pdf.exe" ]; then
    echo "ERREUR: $bundle/gestion-pdf.exe introuvable après PyInstaller" >&2
    exit 1
fi

echo ">> Compression ZIP (via python, fiable sous Git Bash)"
cd "$bundle"
python -m zipfile -c ../gestion-pdf-windows-x64.zip .
cd ../../..

sha256sum dist/windows/gestion-pdf-windows-x64.zip > dist/windows/gestion-pdf-windows-x64.zip.sha256
if [ ! -s dist/windows/gestion-pdf-windows-x64.zip ]; then
    echo "ERREUR: ZIP vide ou absent" >&2
    exit 1
fi
echo ">> ZIP portable généré : dist/windows/gestion-pdf-windows-x64.zip ($(du -h dist/windows/gestion-pdf-windows-x64.zip | cut -f1))"
