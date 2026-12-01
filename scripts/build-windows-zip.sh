#!/usr/bin/env bash
# Construit le ZIP portable Windows (gestion-pdf-windows-x64.zip) dans dist/.
#
# IMPORTANT : PyInstaller ne se cross-compile pas fiablement depuis Linux.
# Ce script doit être exécuté SUR WINDOWS (poste de dev Windows, ou runner
# windows-latest de la CI GitHub Actions qui fournit bash) avec Python 3.12+ installé :
#     pip install -e ".[dev]"
#     scripts/build-windows-zip.sh
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p dist

pyinstaller --clean --noconfirm --distpath dist/windows --workpath dist/windows-build \
    packaging/windows/gestion-pdf.spec

# Compression en ZIP portable : dossier complet, gestion-pdf.exe à la racine.
cd dist/windows/gestion-pdf
zip -r -q ../gestion-pdf-windows-x64.zip .
cd ../../..

sha256sum dist/windows/gestion-pdf-windows-x64.zip > dist/gestion-pdf-windows-x64.zip.sha256
echo ">> ZIP portable généré : dist/windows/gestion-pdf-windows-x64.zip"
