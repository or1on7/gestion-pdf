# -*- mode: python ; coding: utf-8 -*-
"""Spec PyInstaller onefile pour l'AppImage (build dans le conteneur Podman)."""

import os

from PyInstaller.utils.hooks import collect_submodules

REPO = os.path.abspath(os.path.join(SPECPATH, "..", ".."))

block_cipher = None

a = Analysis(
    [os.path.join(REPO, "packaging", "appimage", "launcher.py")],
    pathex=[os.path.join(REPO, "src")],
    binaries=[],
    datas=[(os.path.join(REPO, "config", "default_topics.yaml"), "config")],
    hiddenimports=collect_submodules("gestion_pdf"),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy.tests"],
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="gestion-pdf",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,  # CLI accessible ; la GUI se lance via `gestion-pdf gui`
    disable_windowed_traceback=False,
)
