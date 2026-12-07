"""OCR via Tesseract embarqué (pytesseract + rendu de page PyMuPDF)."""

from __future__ import annotations

import io
import os
import shutil
import sys
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image

from ...domain.errors import PdfExtractionError


def _bundled_tesseract() -> Path | None:
    """Tesseract embarqué avec le paquet :
    - AppImage : `usr/bin/tesseract` (dans $APPDIR, trouvé via PATH) ;
    - ZIP Windows : dossier `tesseract/` à côté de l'exécutable.
    """
    # exécutable PyInstaller (onefile) : ressources extraites dans sys._MEIPASS
    base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    candidates = [
        base / "tesseract" / "tesseract.exe",  # ZIP Windows
        base / "usr" / "bin" / "tesseract",  # AppImage (layout AppDir)
        base / "tesseract.exe",
    ]
    for c in candidates:
        if c.exists():
            return c
    found = shutil.which("tesseract")  # PATH (AppRun AppImage, ou tesseract installé)
    return Path(found) if found else None


class TesseractOcr:
    """OCR d'une page : rendu PNG à 200 dpi puis `tesseract`."""

    def __init__(self, dpi: int = 200) -> None:
        self._dpi = dpi
        exe = _bundled_tesseract()
        if exe is not None:
            pytesseract.pytesseract.tesseract_cmd = str(exe)
            tessdata = exe.parent / "tessdata"
            if not tessdata.exists():
                tessdata = exe.parent.parent / "share" / "tesseract-ocr" / "5" / "tessdata"
            if tessdata.exists():
                os.environ["TESSDATA_PREFIX"] = str(tessdata)

    def ocr_page(self, path: Path, page_number: int, languages: str) -> str:
        try:
            with pymupdf.open(path) as doc:
                page = doc[page_number - 1]
                pix = page.get_pixmap(dpi=self._dpi)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                return str(pytesseract.image_to_string(img, lang=languages))
        except Exception as exc:
            raise PdfExtractionError(path, f"OCR page {page_number}: {exc}") from exc
