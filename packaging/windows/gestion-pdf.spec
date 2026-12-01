# -*- mode: python ; coding: utf-8 -*-
"""Spec PyInstaller (--onedir) pour le ZIP portable Windows.

Exécuté UNIQUEMENT sur Windows (CI windows-latest ou poste Windows) :
    pyinstaller --clean --noconfirm packaging/windows/gestion-pdf.spec
"""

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
    excludes=["tkinter", "matplotlib"],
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
    console=True,  # console conservée : CLI utilisable dans le ZIP portable
    disable_windowed_traceback=False,
)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, strip=False, upx=False, name="gestion-pdf")
