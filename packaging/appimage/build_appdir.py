#!/usr/bin/env python3
"""Assemble l'AppDir de gestion-pdf (exécuté dans le conteneur Podman).

1. PyInstaller --onefile → binaire `gestion-pdf`
2. Copie le binaire et la taxonomie dans l'AppDir
3. Écrit AppRun, le .desktop et l'icône

Ensuite : `appimagetool packaging/appimage/AppDir dist/gestion-pdf-x86_64.AppImage`
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[2]
APPDIR = REPO / "packaging" / "appimage" / "AppDir"
DIST = REPO / "dist" / "pyinstaller"

APPRUN = """#!/bin/sh
# Lanceur AppImage — rend l'AppDir autonome (binaire autonome).
HERE="$(dirname "$(readlink -f "$0")")"
export APPDIR="$HERE"
export PATH="$APPDIR/usr/bin:$PATH"
export LD_LIBRARY_PATH="$APPDIR/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$APPDIR/usr/bin/gestion-pdf" "$@"
"""

DESKTOP = """[Desktop Entry]
Name=gestion-pdf
Comment=Scan, recherche, classification et renommage de PDF (100 % local)
Exec=gestion-pdf gui
Icon=gestion-pdf
Type=Application
Categories=Office;Utility;
MimeType=application/pdf;
"""


def run_pyinstaller() -> Path:
    import PyInstaller.__main__

    spec = REPO / "packaging" / "appimage" / "gestion-pdf.spec"
    PyInstaller.__main__.run(
        ["--clean", "--noconfirm", "--distpath", str(DIST), "--workpath", str(REPO / "dist" / "pybuild"), str(spec)]
    )
    binary = DIST / "gestion-pdf"
    if not binary.exists():
        raise RuntimeError(f"binaire PyInstaller introuvable: {binary}")
    return binary


def make_icon(appdir: Path) -> None:
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([8, 8, size - 8, size - 8], radius=40, fill=(178, 34, 34, 255))
    try:
        font = ImageFont.load_default(size=110)
    except TypeError:
        font = ImageFont.load_default()
    text = "PDF"
    bbox = draw.textbbox((0, 0), text, font=font)
    draw.text(((size - (bbox[2] - bbox[0])) / 2, (size - (bbox[3] - bbox[1])) / 2 - 10), text, fill="white", font=font)
    icon = appdir / "gestion-pdf.png"
    img.save(icon)
    icons_dir = appdir / "usr" / "share" / "icons" / "hicolor" / "256x256" / "apps"
    icons_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(icon, icons_dir / "gestion-pdf.png")


def main() -> int:
    if APPDIR.exists():
        shutil.rmtree(APPDIR)
    (APPDIR / "usr" / "bin").mkdir(parents=True)

    binary = run_pyinstaller()
    shutil.copy2(binary, APPDIR / "usr" / "bin" / "gestion-pdf")
    os.chmod(APPDIR / "usr" / "bin" / "gestion-pdf", 0o755)

    cfg_dst = APPDIR / "usr" / "share" / "gestion-pdf" / "config"
    cfg_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / "config" / "default_topics.yaml", cfg_dst / "default_topics.yaml")

    apprun = APPDIR / "AppRun"
    apprun.write_text(APPRUN, encoding="utf-8")
    os.chmod(apprun, 0o755)

    (APPDIR / "gestion-pdf.desktop").write_text(DESKTOP, encoding="utf-8")
    apps_dir = APPDIR / "usr" / "share" / "applications"
    apps_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(APPDIR / "gestion-pdf.desktop", apps_dir / "gestion-pdf.desktop")

    make_icon(APPDIR)
    print(f"AppDir prêt : {APPDIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
