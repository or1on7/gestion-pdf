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
# Le ZIP embarque aussi Tesseract (binaire Windows UB-Mannheim + tessdata
# fra/eng/osd) pour que l'OCR fonctionne sur une machine Windows nue.
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p dist

TESSERACT_VERSION="${TESSERACT_VERSION:-5.5.0}"
TESSERACT_URL="https://github.com/UB-Mannheim/tesseract/releases/download/${TESSERACT_VERSION}/tesseract-ocr-w64-setup-${TESSERACT_VERSION}.exe"

echo ">> PyInstaller (dossier dist/windows/gestion-pdf)"
python -m PyInstaller --clean --noconfirm \
    --distpath dist/windows --workpath dist/windows-build \
    packaging/windows/gestion-pdf.spec

bundle="dist/windows/gestion-pdf"

echo ">> Tesseract Windows ${TESSERACT_VERSION} embarqué"
if [ ! -f dist/tesseract-installer.exe ]; then
    curl -fL "$TESSERACT_URL" -o dist/tesseract-installer.exe
fi
rm -rf dist/tesseract-install
# l'installateur attend un chemin Windows : /D en dernier, au format C:\...
win_dest="$(cygpath -w "$(pwd)/dist/tesseract-install")"
./dist/tesseract-installer.exe //S "//D=$win_dest"
mkdir -p "$bundle/tesseract/tessdata"
cp dist/tesseract-install/tesseract.exe "$bundle/tesseract/" 2>/dev/null || true
# les DLL et le dossier complet (sauf tessdata qu'on filtre) :
cp -r dist/tesseract-install/. "$bundle/tesseract/" 2>/dev/null || true
rm -rf "$bundle/tesseract/tessdata"
mkdir -p "$bundle/tesseract/tessdata"
for lang in fra eng osd; do
    cp "dist/tesseract-install/tessdata/${lang}.traineddata" "$bundle/tesseract/tessdata/"
done
# le code (TesseractOcr) détecte ce dossier et règle tesseract_cmd + TESSDATA_PREFIX

echo ">> Compression ZIP (via python, fiable sous Git Bash)"
cd "$bundle"
python -m zipfile -c ../gestion-pdf-windows-x64.zip .
cd ../../..

sha256sum dist/windows/gestion-pdf-windows-x64.zip > dist/gestion-pdf-windows-x64.zip.sha256
echo ">> ZIP portable généré : dist/windows/gestion-pdf-windows-x64.zip ($(du -h dist/windows/gestion-pdf-windows-x64.zip | cut -f1))"
