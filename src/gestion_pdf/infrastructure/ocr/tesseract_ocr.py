"""OCR via Tesseract embarqué (pytesseract + rendu de page PyMuPDF)."""

from __future__ import annotations

import io
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image

from ...domain.errors import PdfExtractionError


class TesseractOcr:
    """OCR d'une page : rendu PNG à 200 dpi puis `tesseract`."""

    def __init__(self, dpi: int = 200) -> None:
        self._dpi = dpi

    def ocr_page(self, path: Path, page_number: int, languages: str) -> str:
        try:
            with pymupdf.open(path) as doc:
                page = doc[page_number - 1]
                pix = page.get_pixmap(dpi=self._dpi)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                return str(pytesseract.image_to_string(img, lang=languages))
        except Exception as exc:
            raise PdfExtractionError(path, f"OCR page {page_number}: {exc}") from exc
