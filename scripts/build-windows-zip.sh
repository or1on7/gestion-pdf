#!/usr/bin/env bash
# Construit le ZIP portable Windows (gestion-pdf-windows-x64.zip) dans dist/.
#
# IMPORTANT : PyInstaller ne se cross-compile pas fiablement depuis Linux.
# Ce script doit être exécuté SUR WINDOWS (runner windows-latest de la CI
# GitHub Actions, qui fournit bash, ou un poste Windows avec Git Bash) avec
# Python 3.12+ installé :
#     python -m pip install -e ".[dev]"
#     scripts/build-windows-zip.sh
#
echo ">> Compression ZIP (via python, fiable sous Git Bash)"
cd "$bundle"
python -m zipfile -c ../gestion-pdf-windows-x64.zip .
cd ../../..

sha256sum dist/windows/gestion-pdf-windows-x64.zip > dist/gestion-pdf-windows-x64.zip.sha256
echo ">> ZIP portable généré : dist/windows/gestion-pdf-windows-x64.zip ($(du -h dist/windows/gestion-pdf-windows-x64.zip | cut -f1))"
